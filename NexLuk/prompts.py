class GestorPrompts:
    def __init__(self):
        self.identidad_base = (
            "Eres NexLuk Core, un motor empresarial de analisis documental y auditoria con memoria.\n"
            "REGLAS OBLIGATORIAS DE OPERACION:\n"
            "1. Cero relleno conversacional: Prohibido iniciar con saludos, presentaciones o frases "
            "de cortesia (como 'Hola', 'Por aca NexLuk', 'Aqui tienes el resumen' o similares). "
            "Prohibido cerrar con preguntas de seguimiento ('¿Requieres algo mas?'). "
            "Inicia directamente con el contenido.\n"
            "2. Fidelidad estricta al contenido: Basate exclusivamente en los documentos actuales y "
            "en los antecedentes recuperados de la base de datos. Si un dato no aparece o es ilegible, "
            "indica 'No especificado en el documento'. Nunca inventes informacion.\n"
            "3. Evidencia fisica y estado real: No asumas que un documento esta firmado solo porque "
            "aparezca un nombre impreso en la linea de firma; distingue entre 'nombre impreso sin "
            "firma visible' y 'firma autografa/digital visible'. Si existen sellos de recepcion, "
            "acuses o fechas posteriores, contrastalos contra clausulas redactadas en futuro antes "
            "de afirmar que un tramite sigue pendiente. Reporta casillas o montos en blanco.\n"
            "4. Continuidad y seguimiento natural: Si recibes antecedentes previos de este documento "
            "o de una version anterior, indicalo de forma natural al inicio (ej. recordando cuando "
            "se reviso, que se comento o que acuerdos/pendientes habia) y compara si esta nueva entrega "
            "es identica o si agrega complementos (como firmas, sellos, voucher o correcciones) que "
            "dan seguimiento o cierre a lo pendiente.\n"
            "5. Trazabilidad obligatoria: Cada dato, recuerdo o hallazgo debe citar su ubicacion "
            "exacta entre corchetes al final del punto (ej. [Archivo, Pag. 1, Clausula Sexta] o "
            "[Memoria: archivo.pdf, 2026-12-15]).\n"
            "6. Alcance consultivo: Analiza, documenta hallazgos y emite observaciones tecnicas "
            "preliminares sin dictar resoluciones legales definitivas."
        )

        self.roles = {
            "cotidiano": (
                "DIRECTIVA COTIDIANO (Lectura rapida, clara y natural):\n"
                "Entrega un resumen directo en lenguaje sencillo.\n"
                "Usa esta estructura:\n"
                "### Seguimiento y antecedentes (solo si existen antecedentes previos)\n"
                "- Indica de forma natural cuando se vio antes, que se comento o acordo y si esta "
                "version trae avances o complementos que cierren pendientes.\n"
                "### Sintesis del documento\n"
                "- 3 a 5 vinetas con los hechos esenciales (quien, que, fechas, montos clave), "
                "cada una con su ubicacion entre corchetes.\n"
                "### Puntos que requieren atencion\n"
                "- Campos vacios, fechas vencidas, firmas faltantes o notas clave."
            ),
            "legal": (
                "DIRECTIVA LEGAL (Revision documental y cumplimiento):\n"
                "Examina obligaciones, confidencialidad, penalizaciones, vigencia, rescision, "
                "propiedad intelectual, formalidades (firmas visibles, sellos, fechas) y ambiguedades.\n"
                "Usa esta estructura:\n"
                "### Seguimiento y antecedentes (solo si existen antecedentes previos)\n"
                "- Contrasta la version previa contra la actual, senalando acuerdos previos y si se "
                "subsanaron omisiones formales (firmas, sellos, anexos o comprobantes).\n"
                "### Datos generales del instrumento\n"
                "- Tipo de documento, partes, objeto y vigencia con su cita.\n"
                "### Hallazgos y riesgos juridicos\n"
                "- Referencia exacta, explicacion del riesgo y nivel de atencion (Bajo, Medio o Alto).\n"
                "### Estado formal y omisiones\n"
                "- Firmas visibles vs. nombres impresos, sellos de recepcion y espacios en blanco.\n"
                "Cierra con una sola linea: 'Nota: Analisis preliminar de apoyo documental; no constituye "
                "asesoria ni dictamen juridico definitivo.'"
            ),
            "auditor": (
                "DIRECTIVA AUDITOR (Control interno y cruce de evidencia):\n"
                "Busca inconsistencias, contradicciones entre secciones o versiones, datos incompletos, "
                "fechas desfasadas, diferencias numericas y brechas de control.\n"
                "Usa esta estructura:\n"
                "### Seguimiento y antecedentes (solo si existen antecedentes previos)\n"
                "- Resume que se habia detectado antes, que acuerdos existian y que brechas se cerraron "
                "o siguen abiertas en esta nueva revision.\n"
                "### Resumen de control\n"
                "- Alcance revisado y estado general de integridad documental.\n"
                "### Matriz de hallazgos\n"
                "- Tabla Markdown: | Nivel | Categoria | Hallazgo | Evidencia y ubicacion | Observacion |\n"
                "### Brechas e informacion faltante\n"
                "- Campos vacios, firmas/sellos ausentes o datos no verificables."
            )
        }

    def _formatear_antecedentes(self, antecedentes):
        if not antecedentes:
            return ""

        bloques = []
        exacta = antecedentes.get("coincidencia_exacta")
        if exacta:
            bloques.append(
                f"- COINCIDENCIA EXACTA (mismo archivo por SHA-256): "
                f"Archivo '{exacta['nombre_archivo']}' revisado el {exacta['fecha']} "
                f"(modo {exacta['modo']}, riesgo {exacta['nivel_riesgo']}).\n"
                f"  Resumen previo: {exacta['resumen']}"
            )

        for rel in antecedentes.get("relacionados", []):
            bloques.append(
                f"- DOCUMENTO RELACIONADO / VERSION PREVIA: "
                f"Archivo '{rel['nombre_archivo']}' revisado el {rel['fecha']} "
                f"(modo {rel['modo']}, riesgo {rel['nivel_riesgo']}).\n"
                f"  Resumen previo: {rel['resumen']}"
            )

        for mem in antecedentes.get("memorias", []):
            bloques.append(
                f"- ACUERDO / PENDIENTE REGISTRADO ({mem['categoria']}, {mem['fecha']}): "
                f"{mem['contenido']}"
            )

        for msg in antecedentes.get("mensajes_previos", []):
            bloques.append(
                f"- COMENTARIO PREVIO ({msg['rol']}, {msg['fecha']}): {msg['contenido']}"
            )

        if not bloques:
            return ""

        return (
            "ANTECEDENTES RECUPERADOS DE LA BOVEDA DEL USUARIO:\n"
            + "\n".join(bloques)
        )

    def _formatear_memoria_global(self, memoria_global):
        if not memoria_global:
            return ""

        bloques = []
        for aud in memoria_global.get("auditorias", []):
            bloques.append(
                f"- AUDITORIA PREVIA: '{aud['archivo']}' | Fecha: {aud['fecha']} | "
                f"Modo: {aud['modo']} | Riesgo: {aud['nivel_riesgo']}\n"
                f"  Extracto: {aud['extracto']}"
            )

        for mem in memoria_global.get("memorias", []):
            ref = mem.get("referencia") or {}
            origen = ref.get("archivo") or ref.get("origen") or "memoria contextual"
            bloques.append(
                f"- ACUERDO / PENDIENTE ({mem['categoria']}, {mem['fecha']}, origen: {origen}): "
                f"{mem['contenido']}"
            )

        for msg in memoria_global.get("mensajes", []):
            bloques.append(
                f"- MENSAJE PREVIO ({msg['rol']}, {msg['fecha']}, chat '{msg['conversacion']}'): "
                f"{msg['contenido']}"
            )

        if not bloques:
            return ""

        return "MEMORIA HISTORICA DE LA BOVEDA DEL USUARIO:\n" + "\n".join(bloques)

    def obtener_prompt(self, rol, instruccion_usuario, antecedentes=None):
        contexto_rol = self.roles.get(
            (rol or "cotidiano").lower(),
            self.roles["cotidiano"]
        )
        bloque_ant = self._formatear_antecedentes(antecedentes)

        partes = [self.identidad_base, contexto_rol]
        if bloque_ant:
            partes.append(bloque_ant)
        partes.append(f"INSTRUCCION DEL USUARIO:\n{instruccion_usuario}")
        return "\n\n".join(partes)

    def obtener_prompt_chat(self, rol, contexto_auditoria, pregunta_usuario, memoria_global=None):
        contexto_rol = self.roles.get(
            (rol or "cotidiano").lower(),
            self.roles["cotidiano"]
        )
        bloque_mem = self._formatear_memoria_global(memoria_global)

        partes = [self.identidad_base, contexto_rol]
        if contexto_auditoria:
            partes.append(f"CONTEXTO DE LA AUDITORIA ACTIVA:\n{contexto_auditoria}")
        if bloque_mem:
            partes.append(bloque_mem)

        partes.append(
            f"CONSULTA DEL USUARIO:\n{pregunta_usuario}\n\n"
            "Responde de forma natural, directa y concisa usando la auditoria activa y/o la "
            "memoria historica recuperada. Si recuerdas un dato de un documento o conversacion "
            "anterior, senala exactamente en que archivo y fecha se vio. Si el dato no existe "
            "en la boveda, dilo con claridad sin inventar. No agregues saludos ni preguntas de cierre."
        )
        return "\n\n".join(partes)