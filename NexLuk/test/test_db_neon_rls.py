"""
tests/test_db_neon_rls.py

Pruebas de integracion contra Neon para verificar:
1. Rechazo de operaciones protegidas sin contexto autenticado valido.
2. Aislamiento estricto entre dos usuarios diferentes bajo RLS.
3. Reutilizacion de la misma conexion fisica del pool sin fugas de contexto
   tras COMMIT y tras ROLLBACK por excepcion.

Requisitos para ejecutar:
- NEXLUK_DATABASE_URL configurada con el rol nexluk_runtime.
- (Opcional, para prueba con filas reales en auditorias):
  NEXLUK_TEST_USER_A_ID y NEXLUK_TEST_USER_B_ID con dos UUID existentes en nexluk.usuarios.
"""

from __future__ import annotations

import os
from uuid import UUID, uuid4

import pytest

from db_neon import (
    AdministradorNeon,
    ContextoUsuarioAutenticado,
    ErrorContextoNoAutorizado,
    _construir_contexto_interno,
)


@pytest.fixture(scope="module")
def db_pool_unico():
    """
    Pool con min_size=1 y max_size=1 para garantizar deterministicamente
    que todas las transacciones reutilicen la misma conexion fisica.
    """
    if not os.getenv("NEXLUK_DATABASE_URL"):
        pytest.skip("NEXLUK_DATABASE_URL no esta configurada.")
    admin_db = AdministradorNeon(min_size=1, max_size=1)
    yield admin_db
    admin_db.cerrar()


def test_rechaza_contexto_invalido_o_falsificado(db_pool_unico: AdministradorNeon):
    # 1. Rechaza None
    with pytest.raises(ErrorContextoNoAutorizado):
        with db_pool_unico.transaccion_autenticada(None):  # type: ignore[arg-type]
            pass

    # 2. Impide construir un ContextoUsuarioAutenticado con un sello falso
    with pytest.raises(ErrorContextoNoAutorizado):
        ContextoUsuarioAutenticado(
            usuario_id=uuid4(),
            rol="administrador",
            sesion_id=uuid4(),
            username="atacante",
            nombre_completo="Falso Admin",
            _sello=object(),
        )


def test_dos_usuarios_no_comparten_contexto_en_transacciones(db_pool_unico: AdministradorNeon):
    uid_a = uuid4()
    uid_b = uuid4()

    ctx_a = _construir_contexto_interno(
        usuario_id=uid_a, rol="usuario", sesion_id=uuid4(), username="test_a"
    )
    ctx_b = _construir_contexto_interno(
        usuario_id=uid_b, rol="usuario", sesion_id=uuid4(), username="test_b"
    )

    with db_pool_unico.transaccion_autenticada(ctx_a) as conn_a:
        res_a = conn_a.execute(
            "SELECT nexluk.ctx_user_id() AS uid, nexluk.ctx_is_admin() AS es_admin"
        ).fetchone()

    with db_pool_unico.transaccion_autenticada(ctx_b) as conn_b:
        res_b = conn_b.execute(
            "SELECT nexluk.ctx_user_id() AS uid, nexluk.ctx_is_admin() AS es_admin"
        ).fetchone()

    assert res_a["uid"] == uid_a
    assert res_a["es_admin"] is False
    assert res_b["uid"] == uid_b
    assert res_b["es_admin"] is False
    assert res_a["uid"] != res_b["uid"]


def test_conexion_reutilizada_no_conserva_contexto_anterior(db_pool_unico: AdministradorNeon):
    uid_admin = uuid4()
    ctx_admin = _construir_contexto_interno(
        usuario_id=uid_admin, rol="administrador", sesion_id=uuid4(), username="admin_test"
    )

    # Transaccion 1: se ejecuta como administrador y termina con COMMIT
    with db_pool_unico.transaccion_autenticada(ctx_admin) as conn1:
        r1 = conn1.execute(
            """
            SELECT
                pg_backend_pid() AS pid,
                current_user AS pg_user,
                nexluk.ctx_user_id() AS uid,
                nexluk.ctx_is_admin() AS es_admin
            """
        ).fetchone()

    assert r1["pg_user"] == "nexluk_runtime"
    assert r1["uid"] == uid_admin
    assert r1["es_admin"] is True

    # Transaccion 2: reutiliza la misma conexion SIN contexto (fail-closed)
    with db_pool_unico.transaccion_auth() as conn2:
        r2 = conn2.execute(
            """
            SELECT
                pg_backend_pid() AS pid,
                nexluk.ctx_user_id() AS uid,
                nexluk.ctx_is_admin() AS es_admin,
                (SELECT count(*) FROM nexluk.auditorias) AS filas_visibles
            """
        ).fetchone()

    assert r2["uid"] is None
    assert r2["es_admin"] is False
    assert r2["filas_visibles"] == 0

    # Transaccion 3: provoca excepcion para confirmar ROLLBACK y limpieza de contexto
    with pytest.raises(ValueError, match="fallo_simulado"):
        with db_pool_unico.transaccion_autenticada(ctx_admin) as conn3:
            check = conn3.execute("SELECT nexluk.ctx_is_admin() AS es_admin").fetchone()
            assert check["es_admin"] is True
            raise ValueError("fallo_simulado")

    # Transaccion 4: tras el ROLLBACK, la conexion devuelta al pool debe seguir limpia
    with db_pool_unico.transaccion_auth() as conn4:
        r4 = conn4.execute(
            "SELECT nexluk.ctx_user_id() AS uid, nexluk.ctx_is_admin() AS es_admin"
        ).fetchone()

    assert r4["uid"] is None
    assert r4["es_admin"] is False


def test_aislamiento_real_de_filas_entre_usuarios(db_pool_unico: AdministradorNeon):
    """
    Si se definen NEXLUK_TEST_USER_A_ID y NEXLUK_TEST_USER_B_ID (UUID reales en nexluk.usuarios),
    inserta una auditoria por usuario, verifica que ninguno ve la del otro y limpia al terminar.
    """
    raw_a = os.getenv("NEXLUK_TEST_USER_A_ID", "").strip()
    raw_b = os.getenv("NEXLUK_TEST_USER_B_ID", "").strip()
    if not raw_a or not raw_b:
        pytest.skip("Define NEXLUK_TEST_USER_A_ID y NEXLUK_TEST_USER_B_ID para probar filas reales.")

    uid_a, uid_b = UUID(raw_a), UUID(raw_b)
    ctx_a = _construir_contexto_interno(usuario_id=uid_a, rol="usuario", sesion_id=uuid4(), username="user_a")
    ctx_b = _construir_contexto_interno(usuario_id=uid_b, rol="usuario", sesion_id=uuid4(), username="user_b")
    ctx_admin = _construir_contexto_interno(usuario_id=uid_a, rol="administrador", sesion_id=uuid4(), username="admin")

    audit_a_id = uuid4()
    audit_b_id = uuid4()

    try:
        with db_pool_unico.transaccion_autenticada(ctx_a) as conn:
            conn.execute(
                """
                INSERT INTO nexluk.auditorias
                    (id, usuario_id, titulo, modo, estado, fecha_creacion, fecha_actualizacion)
                VALUES (%s, %s, 'Prueba Aislamiento A', 'auditor', 'completado', now(), now())
                """,
                (audit_a_id, uid_a),
            )

        with db_pool_unico.transaccion_autenticada(ctx_b) as conn:
            conn.execute(
                """
                INSERT INTO nexluk.auditorias
                    (id, usuario_id, titulo, modo, estado, fecha_creacion, fecha_actualizacion)
                VALUES (%s, %s, 'Prueba Aislamiento B', 'legal', 'completado', now(), now())
                """,
                (audit_b_id, uid_b),
            )

        # Usuario A solo ve su fila; no puede ver la de B
        with db_pool_unico.transaccion_autenticada(ctx_a) as conn:
            ids_a = {
                r["id"]
                for r in conn.execute(
                    "SELECT id FROM nexluk.auditorias WHERE id = ANY(%s)",
                    ([audit_a_id, audit_b_id],),
                ).fetchall()
            }
        assert ids_a == {audit_a_id}

        # Usuario B solo ve su fila; no puede ver la de A
        with db_pool_unico.transaccion_autenticada(ctx_b) as conn:
            ids_b = {
                r["id"]
                for r in conn.execute(
                    "SELECT id FROM nexluk.auditorias WHERE id = ANY(%s)",
                    ([audit_a_id, audit_b_id],),
                ).fetchall()
            }
        assert ids_b == {audit_b_id}

        # Administrador ve ambas
        with db_pool_unico.transaccion_autenticada(ctx_admin) as conn:
            ids_admin = {
                r["id"]
                for r in conn.execute(
                    "SELECT id FROM nexluk.auditorias WHERE id = ANY(%s)",
                    ([audit_a_id, audit_b_id],),
                ).fetchall()
            }
        assert ids_admin == {audit_a_id, audit_b_id}

    finally:
        # Limpieza garantizada usando contexto de administrador
        with db_pool_unico.transaccion_autenticada(ctx_admin) as conn:
            conn.execute(
                "DELETE FROM nexluk.auditorias WHERE id = ANY(%s)",
                ([audit_a_id, audit_b_id],),
            )