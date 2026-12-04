"""0.13.53: a «Como retomar» that starts with the state of the work («Aparcado hasta …», «Esperando a …», «Lo lleva
otra sesión …») is not relieved. 3-tier-memory, F5 of its threads plan (p-9d305886ae): when there is nothing to do
today the closing line no longer starts with «Ninguno» but with the state of its thread, in the last turn
(«🔁 Como retomar: Aparcado hasta …») or in the session file's «## Como retomar». lookout read it as a normal block,
found its p-id open and relieved parked work (vigente). The rule: it goes to the user's modal, like a «Ninguno» that
cites an open pendiente; with every cited id closed it is finished (CERRADO).
Run: python3 -m unittest tests/test_lookout_01353.py
"""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_lookout_0130 as t130  # noqa: E402
import test_lookout_f3 as f3  # noqa: E402

import test_lookout_0139 as t139  # noqa: E402

import decisiones  # noqa: E402
import digest  # noqa: E402
import registry  # noqa: E402
import relevo  # noqa: E402
import retomar  # noqa: E402

A = "p-0a0a0a0a01"
B = "p-0a0a0a0a02"
FIN = "El supervisor confirmó que no me queda nada, así que termino aquí."
NBSP = " "
APARCADO = ("Aparcado hasta 2026-12-20 — hilos: medir el cierre nuevo (%s). Hoy no hay nada; el prompt va en el "
            "recordatorio de calendario." % A)
ESPERANDO = "Esperando a que el usuario instale 2.80.0 (revisar 2026-12-10) — hilos: medir el cierre nuevo (%s)." % A
LO_LLEVA = "Lo lleva otra sesión — hilos: medir el cierre nuevo (%s) en [[sessions/2026-12-01-otra]]." % A
FRASES = (APARCADO, ESPERANDO, LO_LLEVA)
CALENDARIO = "\n\n```\nProyecto: 3-tier-memory\nRetomamos: medir el cierre nuevo _id: %s_\n```\n" % A


def write_row(path, ts):
    return {"type": "assistant", "timestamp": t130.iso(ts),
            "message": {"content": [{"type": "tool_use", "name": "Write", "input": {"file_path": path, "content": "x"}}]}}


class BloqueTest(unittest.TestCase):
    def test_the_state_line_is_the_block_not_the_calendar_fence(self):
        estado, blk = retomar.bloque("Cierre.\n\n🔁 Como retomar: " + APARCADO + CALENDARIO)
        self.assertEqual(estado, "hay")
        self.assertTrue(blk.startswith("Aparcado hasta"), blk)

    def test_a_state_line_without_a_pid_is_not_nothing(self):
        estado, blk = retomar.bloque("🔁 Como retomar: Aparcado hasta 2026-12-20 — hilos: medir.")
        self.assertEqual(estado, "hay")
        r = retomar.info("🔁 Como retomar: Aparcado hasta 2026-12-20 — hilos: medir.", time.time(), [], [])
        self.assertEqual((r["estado"], r["motivo"]), ("ambiguo", "el bloque no cita ningún pendiente; " + retomar.ESPERA))


class EstadoTest(t130.CierraPestanaTest):
    def memoria(self, pendientes, seccion=None):
        os.makedirs(os.path.join(self.repo, "memory", "sessions"), exist_ok=True)
        with open(os.path.join(self.repo, "memory", "_pendientes.md"), "w") as fh:
            fh.write(pendientes)
        self.ficha = os.path.join(self.repo, "memory", "sessions", "2026-12-04-hilos.md")
        if seccion is not None:
            with open(self.ficha, "w") as fh:
                fh.write("---\ntype: session\nsession_id: s1\n---\n# Hilos\n\n## Como retomar\n\n%s\n\n## Related\n"
                         "- [[_session-index]]\n" % seccion)
        f3.git(self.repo, "add", "memory")
        f3.git(self.repo, "commit", "-q", "-m", "m")
        f3.git(self.repo, "push", "-q")

    def abierto(self, *ids):
        return "".join("- [ ] 2026-12-04 Medir el cierre nuevo — _id: %s_\n" % p for p in ids)

    def en_ficha(self, seccion, pendientes=None):
        self.memoria(pendientes or self.abierto(A), seccion)
        now = time.time()
        self.transcript("s1", [t130.u_text("checkpoint", now - 300), write_row(self.ficha, now - 200)])
        self.last(FIN)

    def r(self):
        return retomar.para_agente(self.pid, "s1")

    def no_se_releva(self, cual):
        r = self.r()
        self.assertEqual(r["estado"], "ambiguo", (cual, r))
        self.assertIn(retomar.ESPERA, r["motivo"], cual)
        d = retomar.describe(r)
        self.assertIn("modal", d, cual)
        self.assertNotIn("lookout relevo", d, cual)
        # the digest clips the line to 160 columns: the recommendation must survive it, the motive may not
        self.assertIn("cerrar recomendado", digest.clip("sidebar (s1) idle: " + d), cual)
        # adversary r1: the real event line, with four ids and a long tab name
        r4 = dict(r, pendientes=[A, B, "p-0a0a0a0a03", "p-0a0a0a0a04"])
        ev = {"event": "idle", "ts": time.time(), "session_id": "s1", "pestana": "una-pestana-con-nombre-largo-de-verdad",
              "nombre": "sidebar", "retomar": r4}
        self.assertIn("cerrar recomendado", digest.clip_evento(ev, digest.describe(ev)), cual)
        e = registry.load(self.pid)["agents"]["s1"]
        self.assertIsNone(self.retiro.bloque_vigente(self.pid, e), cual)
        ok, msg = self.cierra(FIN)
        self.assertFalse(ok, (cual, msg))
        self.assertIn(self.retiro.NO_CIERRE_ESPERA, msg, cual)
        self.assertFalse(registry.load(self.pid)["agents"]["s1"].get("retirado"), cual)
        self.assertEqual(relevo.retomar_de_ficha(self.pid, e), "", cual)
        return r

    def test_the_three_states_in_the_last_turn_go_to_the_modal(self):
        self.memoria(self.abierto(A))
        for frase in FRASES:
            with self.subTest(frase=frase):
                self.last("Cierre hecho.\n\n🔁 Como retomar: " + frase)
                self.no_se_releva(frase)

    def test_the_three_states_in_the_session_file_go_to_the_modal(self):
        for frase in FRASES:
            with self.subTest(frase=frase):
                self.en_ficha(frase)
                r = self.no_se_releva(frase)
                self.assertIn("2026-12-04-hilos.md", r["motivo"])

    def test_formatting_variants(self):
        self.memoria(self.abierto(A))
        for texto in ("**Como retomar** — _Aparcado hasta_ 2026-12-20 — hilos: medir (%s)." % A,
                      "Como retomar: Lo lleva otra sesion — hilos: medir (%s)." % A,
                      "Como retomar: Lo lleva otra sesión — hilos: medir (%s)." % A,
                      "Como retomar: Aparcado" + NBSP + "hasta 2026-12-20 (%s)." % A,
                      "Como retomar: Esperando" + NBSP + "a alguien (revisar 2026-12-10) — medir (%s)." % A,
                      "Como retomar: Esperando al usuario (revisar 2026-12-10) — medir (%s)." % A,
                      "Como retomar: Esperando a que salga 2.80.0 — medir (%s)." % A,
                      "Como retomar: Esperando aprobación del usuario — medir (%s)." % A,
                      "Como retomar: Aparcados hasta 2026-12-20 — medir (%s)." % A,
                      "Como retomar: La lleva otra sesión — medir (%s)." % A,
                      "Como retomar: _Lo lleva otra sesión_ — medir (%s)." % A,
                      "🔁 Como retomar: Aparcada hasta 2026-12-20 — medir (%s)." % A,
                      "## Como retomar\n\nAparcado hasta 2026-12-20 — medir (%s).\n" % A,
                      "Como retomar: Pausado hasta 2026-12-20 — medir (%s)." % A,
                      "Como retomar: En espera de la instalación — medir (%s)." % A,
                      "Como retomar: Lo lleva otro agente — medir (%s)." % A,
                      "Como retomar:\n\n1. Esperando a alguien — medir (%s)." % A):
            with self.subTest(texto=texto):
                self.last(texto)
                self.no_se_releva(texto)

    def test_a_calendar_fence_under_the_line_does_not_hide_it(self):
        self.memoria(self.abierto(A))
        self.last("Cierre.\n\n🔁 Como retomar: " + APARCADO + CALENDARIO)
        self.no_se_releva("turno + calendario")

    def test_a_calendar_fence_in_the_session_file_does_not_hide_it(self):
        self.en_ficha(APARCADO + CALENDARIO)
        self.no_se_releva("ficha + calendario")

    def test_a_normal_block_that_mentions_parked_work_is_still_vigente(self):
        self.memoria(self.abierto(A, B))
        self.last("🔁 Como retomar:\n\n```\nTarea principal: medir el cierre (%s) — aparcada hasta 2026-12-20.\n"
                  "Proximo paso: arreglar el compactador (%s).\n```\n" % (A, B))
        r = self.r()
        self.assertEqual(r["estado"], "vigente", r)
        self.assertEqual(r["pendientes"], [A, B])
        self.assertIn("lookout relevo", retomar.describe(r))

    def test_a_state_line_without_a_pid_in_the_session_file_goes_to_the_modal(self):
        self.en_ficha("Aparcado hasta 2026-12-20 — hilos: medir el cierre nuevo. Hoy no hay nada.")
        r = self.r()
        self.assertEqual(r["estado"], "ambiguo", r)
        self.assertIn("el bloque no cita ningún pendiente", r["motivo"])
        self.assertIn(retomar.ESPERA, r["motivo"])
        ok, msg = self.cierra(FIN)
        self.assertFalse(ok, msg)
        self.assertIn(self.retiro.NO_CIERRE_ESPERA, msg)

    def cierra_con_si(self):
        it = decisiones.abre(self.pid, "¿Cierro su pestaña, lo reinicio o lo dejo?", ["sidebar"], notificar=False,
                             si_es="Cerrar su pestaña", tipo="cierre")
        t139.modal(self.pid, it["id"], "Cerrar su pestaña")
        e = registry.load(self.pid)["agents"]["s1"]
        return self.retiro.cierra(self.pid, e, "", fin_timeout=1, log=lambda m: None, confirmo=it["id"])

    def test_the_users_yes_in_the_modal_closes_it_by_both_routes(self):
        # the modal's close option is not a dead end: with the user's yes (dN) it closes
        self.memoria(self.abierto(A))
        self.last("🔁 Como retomar: " + APARCADO + CALENDARIO)
        ok, msg = self.cierra_con_si()
        self.assertTrue(ok, msg)

    def test_the_users_yes_closes_it_from_the_session_file(self):
        self.en_ficha(APARCADO + CALENDARIO)
        ok, msg = self.cierra_con_si()
        self.assertTrue(ok, msg)

    def test_codex_r1_inputs(self):
        self.memoria(self.abierto(A))
        for texto in (
                # a calendar prompt that itself says «Como retomar: …» under the state line
                "Como retomar: Aparcado hasta 2026-12-20 — medir (%s).\n\n```\nComo retomar: Medir el cierre (%s).\n```\n"
                % (A, A),
                "## Como retomar\n1. **Aparcado hasta 2026-12-20** — medir (%s).\n" % A,
                "Como retomar: Medir (%s).\n\nComo" % A + NBSP + "retomar: Aparcado hasta 2026-12-20 (%s).\n" % A):
            with self.subTest(texto=texto):
                self.last(texto)
                self.no_se_releva(texto)

    def test_codex_r1_session_files(self):
        casos = (("## Como retomar: Aparcado hasta 2026-12-20 (%s)\n\n```\nMedir el cierre (%s)\n```\n" % (A, A)),
                 ("## COMO RETOMAR\nAparcado hasta 2026-12-20 (%s)\n" % A))
        for n, cuerpo in enumerate(casos):
            with self.subTest(cuerpo=cuerpo):
                self.memoria(self.abierto(A) + "<!-- caso %d -->\n" % n)
                with open(self.ficha, "w") as fh:
                    fh.write("---\ntype: session\nsession_id: s1\n---\n# Hilos\n\n" + cuerpo + "\n## Related\n")
                f3.git(self.repo, "add", "memory")
                f3.git(self.repo, "commit", "-qm", "ficha")
                f3.git(self.repo, "push", "-q")
                now = time.time()
                self.transcript("s1", [t130.u_text("checkpoint", now - 300), write_row(self.ficha, now - 200)])
                self.last(FIN)
                self.no_se_releva(cuerpo)

    def test_codex_r1_without_memory_or_timestamp_it_stays_parked(self):
        texto = "Como retomar: Aparcado hasta 2026-12-20 (%s)." % A
        r = retomar.info(texto, time.time(), [], [])
        self.assertEqual(r["estado"], "ambiguo")
        self.assertIn(retomar.ESPERA, r["motivo"])
        self.assertIn("cerrar recomendado", retomar.accion(r))
        self.memoria(self.abierto(A))
        r = retomar.info(texto, None, [self.repo], [])
        self.assertIn(retomar.ESPERA, r["motivo"])

    def test_codex_r2_inputs(self):
        self.memoria(self.abierto(A))
        fence = "```"
        for texto in (
                "🔁 Siguiente sesión — copia y pega\n%stext\nComo retomar: Aparcado hasta 2026-12-20 — medir (%s).\n%s\n"
                % (fence, A, fence),
                "Como retomar: Aparcado hasta 2026-12-20 (%s).\n~~~text\nComo retomar: Medir el cierre (%s).\n~~~\n"
                % (A, A),
                "Como retomar: Aparcado hasta 2026-12-20 (%s).\n> %stext\n> Como retomar: Medir (%s).\n> %s\n"
                % (A, fence, A, fence),
                "Como retomar: En pausa hasta 2026-12-20 — medir (%s)." % A,
                "Como retomar: A la espera de la instalación — medir (%s)." % A,
                "Como retomar: Lo tiene otra sesión — medir (%s)." % A):
            with self.subTest(texto=texto):
                self.last(texto)
                self.no_se_releva(texto)

    def test_codex_r2_no_regressions_against_main(self):
        self.memoria(self.abierto(A))
        fence = "```"
        # a fenced «Ninguno» that cites an open pendiente under «Siguiente sesión» stays NINGUNO_CITA (main)
        self.last("🔁 Siguiente sesión — copia y pega\n%stext\nComo retomar: Ninguno — %s sigue abierto.\n%s\n"
                  % (fence, A, fence))
        r = self.r()
        self.assertEqual((r["estado"], r["motivo"]), ("ambiguo", retomar.NINGUNO_CITA))
        # an English identifier in code is not parked work
        self.last("Como retomar:\n%spython\nwaiting = False  # %s\n# Proximo paso: corregir esto.\n%s\n"
                  % (fence, A, fence))
        self.assertEqual(self.r()["estado"], "vigente")
        # adversary r2: a prose «Siguiente sesión» line, then the only block inside a fence, still a block
        estado, blk = retomar.bloque("Siguiente sesión: lo dejo abajo.\n\nuno\ndos\ntres\ncuatro\n\n%s\n## Como "
                                     "retomar\nProximo paso: medir (%s)\n%s\n" % (fence, A, fence))
        self.assertEqual(estado, "hay")
        self.assertIn(A, blk)

    def test_codex_r3(self):
        self.memoria(self.abierto(A))
        fence = "```"
        # a numbered header is not a header, as on main: it neither replaces a live block nor closes it silently
        self.last("Como retomar: Medir (%s).\n\n9. Como retomar: Ninguno — correcto.\n" % A)
        self.assertEqual(self.r()["estado"], "vigente")
        self.last("Como retomar: Ninguno\n1. Como retomar: Medir %s\n" % A)
        self.assertEqual(self.r()["motivo"], retomar.NINGUNO_CITA)
        # an empty quote line before the state line
        texto = "## Como retomar — copia y pega\n>\n> Aparcado hasta 2026-12-20 — %s\n> %stext\n> Medir %s\n> %s\n" % (
            A, fence, A, fence)
        self.last(texto)
        self.no_se_releva(texto)
        # an annotated assignment in code is not parked work
        self.last("Como retomar:\n%spython\naparcado: bool = False  # %s\n%s\n" % (fence, A, fence))
        self.assertEqual(self.r()["estado"], "vigente")

    def test_codex_r3_session_file_heading_at_end_of_file(self):
        self.memoria(self.abierto(A))
        with open(self.ficha, "w") as fh:
            fh.write("---\ntype: session\nsession_id: s1\n---\n## Como retomar: Aparcado hasta 2026-12-20 — %s" % A)
        f3.git(self.repo, "add", "memory")
        f3.git(self.repo, "commit", "-qm", "ficha")
        f3.git(self.repo, "push", "-q")
        now = time.time()
        self.transcript("s1", [t130.u_text("checkpoint", now - 300), write_row(self.ficha, now - 200)])
        self.last(FIN)
        self.no_se_releva("ficha sin salto final")

    def test_codex_r2_all_closed_without_timestamp_is_cerrado(self):
        self.memoria("- [x] 2026-12-04 Medir — _id: %s_\n" % A)
        r = retomar.info("Como retomar: Aparcado hasta 2026-12-20 (%s)." % A, None, [self.repo], [])
        self.assertTrue(r["motivo"].startswith(retomar.CERRADO), r)

    def test_everything_it_cites_closed_closes(self):
        self.memoria("- [x] 2026-12-04 Medir el cierre nuevo — _id: %s_\n" % A)
        self.last("🔁 Como retomar: " + APARCADO)
        r = self.r()
        self.assertTrue(r["motivo"].startswith(retomar.CERRADO), r)
        ok, msg = self.cierra()
        self.assertTrue(ok, msg)


if __name__ == "__main__":
    unittest.main()
