"""Offline agent tests: actual validation with mock model and data providers."""
import json
import copy
import pathlib
import sys
import unittest
from unittest.mock import Mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "api"))
sys.path.insert(0, "/app")
from agent import run, native_plan, TOOL_NAMES, verify, verified_quote, InvalidModelResponse, BusinessError
from unittest.mock import patch

ID = "INV-DEMO-TEST-FAR27"
ROW = {"chunk_id": 8, "document_id": "LAB-FAR", "version": "2.0", "source_uri": "docs/LAB-FAR_2.0.md",
       "source_type": "synthetic", "area": "FAR", "section": "§2", "page": None,
       "content": "O teto fictício de 1400 cêntimos limita o valor unitário."}
SNAPSHOT = {"invoice": {"id": ID, "status": "validated", "area_code": "FAR"},
            "lines": [{"status": "validated", "reason_code": "DEMO-TETO", "quantity": 2,
                       "claimed_unit_cents": 1600, "claimed_cents": 3200, "approved_cents": 2800,
                       "difference_cents": 400, "rule": {"cap_cents": 1400, "document_id": "LAB-FAR", "version": "2.0", "section_ref": "§2"}}],
            "totals": {"claimed_cents": 3200, "approved_cents": 2800, "difference_cents": 400}}
ANSWER = {"status": "grounded", "answer": "O teto fictício limita o valor apurado.",
          "evidence": [{"chunk_id": 8, "quote": ROW["content"]}]}


def call(name, args=None):
    return {"type": "function", "function": {"name": name, "arguments": args if args is not None else {"invoice_id": ID}}}


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.planner = Mock(return_value={"tool_calls": [call(n) for n in TOOL_NAMES]})
        self.generator = Mock(return_value=ANSWER)
        self.read = Mock(return_value=SNAPSHOT)
        self.policy = Mock(return_value=[ROW])
        self.model = Mock(return_value={"name": "fake-model"})

    def run_agent(self):
        return run(ID, "Explica a diferença.", planner=self.planner, generator=self.generator,
                   read_results=self.read, read_policy=self.policy, get_model=self.model)

    def test_native_request_shape(self):
        with patch("agent._request", return_value={"done": True, "message": {"tool_calls": [call(TOOL_NAMES[0])]}}) as req:
            native_plan([{"role": "user", "content": "test"}], [{"type": "function"}])
            path, body = req.call_args.args
            self.assertEqual(path, "/api/chat")
            self.assertIn("tools", body)
            self.assertNotIn("format", body)
            self.assertFalse(body["stream"])

    def test_two_native_calls_and_facts(self):
        result = self.run_agent()
        self.assertEqual(result["status"], "grounded")
        self.assertEqual(result["facts"], SNAPSHOT)
        self.assertEqual(result["citations"][0]["version"], "2.0")
        self.assertTrue(result["requires_human_review"])
        self.assertEqual(len(result["tool_trace"]), 2)
        self.read.assert_called_once_with(ID)
        self.policy.assert_called_once_with(SNAPSHOT)
        messages = self.generator.call_args.args[0]
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        context = json.loads(messages[1]["content"])
        self.assertEqual(context["invoice_results"]["totals"], SNAPSHOT["totals"])
        self.assertEqual(context["policy_evidence"], [{"chunk_id": 8, "section": ROW["section"], "content": ROW["content"]}])
        self.assertEqual(context["question"], "Explica a diferença.")
        self.assertEqual(result["prompt_version"], "agent-v1.4")

    def test_two_rounds_reverse_order(self):
        self.planner.side_effect = [{"tool_calls": [call(n)]} for n in reversed(TOOL_NAMES)]
        self.assertEqual(self.run_agent()["status"], "grounded")
        self.assertEqual(self.planner.call_count, 2)
        self.read.assert_called_once()
        # Tool messages remain in the native planning history.
        second_round = self.planner.call_args_list[1].args[0]
        self.assertTrue(any(m.get("role") == "tool" and m.get("tool_name") == TOOL_NAMES[1]
                            for m in second_round))

    def test_model_abstention_remains_insufficient(self):
        self.generator.return_value = {"status": "insufficient", "answer": "", "evidence": []}
        result = self.run_agent()
        self.assertEqual(result["status"], "insufficient")
        self.assertEqual(result["reason"], "model_abstained")
        self.assertEqual(result["citations"], [])
        self.assertEqual(len(result["tool_trace"]), 2)

    def test_unknown_tool_rejects_whole_batch(self):
        self.planner.return_value = {"tool_calls": [call(TOOL_NAMES[0]), call("pay_invoice")]}
        self.assertEqual(self.run_agent()["status"], "insufficient")
        self.read.assert_not_called()
        self.generator.assert_not_called()

    def test_other_invoice_denied(self):
        self.planner.return_value = {"tool_calls": [call(TOOL_NAMES[0], {"invoice_id": "INV-DEMO-OTHER"})]}
        self.assertEqual(self.run_agent()["status"], "insufficient")
        self.read.assert_not_called()

    def test_extra_arguments_rejected(self):
        self.planner.return_value = {"tool_calls": [call(TOOL_NAMES[0], {"invoice_id": ID, "sql": "SELECT 1"})]}
        self.assertEqual(self.run_agent()["status"], "insufficient")
        self.read.assert_not_called()

    def test_repeated_tool_rejected(self):
        self.planner.return_value = {"tool_calls": [call(TOOL_NAMES[0])]}
        self.assertEqual(self.run_agent()["status"], "insufficient")
        self.read.assert_called_once()
        self.generator.assert_not_called()

    def test_no_tool_abstains(self):
        self.planner.return_value = {"content": "invented"}
        self.assertEqual(self.run_agent()["status"], "insufficient")
        self.read.assert_not_called()

    def test_no_evidence_abstains(self):
        self.policy.return_value = []
        self.assertEqual(self.run_agent()["reason"], "missing_policy_or_pending_results")
        self.generator.assert_not_called()

    def test_unverified_quote(self):
        self.generator.return_value = dict(ANSWER, evidence=[{"chunk_id": 8, "quote": "Esta regra não existe."}])
        self.assertEqual(self.run_agent()["status"], "insufficient")

    def test_invented_chunk(self):
        self.generator.return_value = dict(ANSWER, evidence=[{"chunk_id": 9999, "quote": ROW["content"]}])
        self.assertEqual(self.run_agent()["status"], "insufficient")

    def test_no_model_amounts(self):
        self.generator.return_value = dict(ANSWER, answer="O valor é 9000.")
        self.assertEqual(self.run_agent()["status"], "insufficient")

    def test_real_model_response_with_verified_section(self):
        quote = ("Com autorização válida e documentação suficiente, o valor apurado de cada linha "
                 "corresponde à quantidade multiplicada pelo menor valor entre o valor unitário "
                 "reclamado e o teto fictício de 1400 cêntimos. A diferença é registada como DEMO-TETO. "
                 "Não é uma tarifa oficial.")
        row = dict(ROW, section="§2 — Conferência financeira simulada",
                   content="## §2 — Conferência financeira simulada\n" + quote)
        response = {"status": "grounded",
                    "answer": ("A diferença ocorre porque o valor unitário reclamado excede o teto "
                               "fictício estabelecido, e a regra aplica o menor valor entre o "
                               "reclamado e o teto, conforme definido no §2 da conferência financeira simulada."),
                    "evidence": [{"chunk_id": 8, "quote": quote}]}
        self.policy.return_value = [row]
        self.generator.return_value = response
        result = self.run_agent()
        self.assertEqual(result["status"], "grounded")
        self.assertEqual(result["answer"], response["answer"])
        self.assertEqual(result["citations"][0]["quote"], quote)
        self.assertEqual(result["facts"], SNAPSHOT)

    def test_verified_section_with_punctuation(self):
        self.generator.return_value = dict(ANSWER, answer="Aplica-se o teto conforme § 2.")
        self.assertEqual(self.run_agent()["status"], "grounded")

    def test_unknown_section_rejected(self):
        for reference in ("§9", "§20", "§2.5"):
            with self.subTest(reference=reference):
                self.generator.return_value = dict(ANSWER, answer="Aplica-se " + reference + ".")
                self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_uncited_section_rejected(self):
        self.policy.return_value = [ROW, dict(ROW, chunk_id=9, section="§3 — Anomalias")]
        self.generator.return_value = dict(ANSWER, answer="Aplica-se §3.")
        self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_verified_section_does_not_allow_amounts(self):
        for amount in ("9000", "14,00 euros", "2027-01-12", "2.0"):
            with self.subTest(amount=amount):
                self.generator.return_value = dict(ANSWER, answer="Conforme §2, " + amount + ".")
                self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_real_model_response_with_verified_cap(self):
        quote = ("Com autorização válida e documentação suficiente, o valor apurado de cada linha "
                 "corresponde à quantidade multiplicada pelo menor valor entre o valor unitário "
                 "reclamado e o teto fictício de 1400 cêntimos. A diferença é registada como DEMO-TETO. "
                 "Não é uma tarifa oficial.")
        row = dict(ROW, section="§2 — Conferência financeira simulada",
                   content="## §2 — Conferência financeira simulada\n" + quote)
        snapshot = copy.deepcopy(SNAPSHOT)
        snapshot["lines"][0]["rule"]["section_ref"] = row["section"]
        response = {"status": "grounded",
                    "answer": ("A diferença entre o valor reclamado e o apurado ocorre porque o valor "
                               "unitário reclamado é superior ao teto fictício de 1400 cêntimos, e o valor "
                               "apurado é limitado a esse teto conforme estabelecido na regra de cap. "
                               "A diferença é registrada com o código DEMO-TETO, conforme definido na seção §2."),
                    "evidence": [{"chunk_id": 8, "quote": quote}]}
        self.policy.return_value = [row]
        self.read.return_value = snapshot
        self.generator.return_value = response
        result = self.run_agent()
        self.assertEqual(result["status"], "grounded")
        self.assertEqual(result["answer"], response["answer"])
        self.assertEqual(result["facts"], snapshot)
        self.assertEqual(result["citations"][0]["quote"], quote)

    def test_cap_with_verified_quote_and_rule(self):
        self.generator.return_value = dict(ANSWER, answer="Aplica-se o teto fictício de 1400 cêntimos.")
        self.assertEqual(self.run_agent()["status"], "grounded")

    def test_cap_without_documentary_quote_rejected(self):
        self.generator.return_value = dict(ANSWER, answer="Aplica-se o teto fictício de 1400 cêntimos.",
            evidence=[{"chunk_id": 8, "quote": "limita o valor unitário."}])
        self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_cap_conflicts_with_rule_rejected(self):
        self.generator.return_value = dict(ANSWER, answer="Aplica-se o teto fictício de 1400 cêntimos.")
        snapshot = copy.deepcopy(SNAPSHOT)
        snapshot["lines"][0]["rule"]["cap_cents"] = 1200
        self.read.return_value = snapshot
        self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_cap_wrong_version_rejected(self):
        self.generator.return_value = dict(ANSWER, answer="Aplica-se o teto fictício de 1400 cêntimos.")
        self.policy.return_value = [dict(ROW, version="1.0")]
        self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_cap_value_cannot_be_reused_as_other_amount(self):
        for answer in ("O valor aprovado é 1400 cêntimos.",
                       "Aplica-se o teto fictício de 1600 cêntimos.",
                       "O teto fictício de 1400 cêntimos gera 9000 euros."):
            with self.subTest(answer=answer):
                self.generator.return_value = dict(ANSWER, answer=answer)
                self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_real_model_full_chunk_escaped_newline(self):
        quote = ("Com autorização válida e documentação suficiente, o valor apurado de cada linha "
                 "corresponde à quantidade multiplicada pelo menor valor entre o valor unitário "
                 "reclamado e o teto fictício de 1400 cêntimos. A diferença é registada como DEMO-TETO. "
                 "Não é uma tarifa oficial.")
        row = dict(ROW, section="§2 — Conferência financeira simulada",
                   content="## §2 — Conferência financeira simulada\n" + quote)
        snapshot = copy.deepcopy(SNAPSHOT)
        snapshot["lines"][0]["rule"]["section_ref"] = row["section"]
        response = {"status": "grounded",
                    "answer": ("A diferença entre o valor reclamado e o apurado ocorre porque o valor "
                               "unitário reclamado excede o teto fictício estabelecido, e a regra aplicada "
                               "limita o valor unitário ao teto fictício de 1400 cêntimos, conforme definido "
                               "em §2 — Conferência financeira simulada."),
                    "evidence": [{"chunk_id": 8, "quote": row["content"].replace("\n", r"\n")}]}
        self.assertGreater(len(row["content"]), 300)
        self.policy.return_value = [row]
        self.read.return_value = snapshot
        self.generator.return_value = response
        result = self.run_agent()
        self.assertEqual(result["status"], "grounded")
        self.assertEqual(result["answer"], response["answer"])
        self.assertEqual(result["facts"], snapshot)
        self.assertEqual(result["citations"][0]["quote"], row["content"])

    def test_real_model_rule_de_cap_from_async_incident(self):
        quote = ("Com autorização válida e documentação suficiente, o valor apurado de cada linha "
                 "corresponde à quantidade multiplicada pelo menor valor entre o valor unitário "
                 "reclamado e o teto fictício de 1400 cêntimos. A diferença é registada como DEMO-TETO. "
                 "Não é uma tarifa oficial.")
        row = dict(ROW, section="§2 — Conferência financeira simulada",
                   content="## §2 — Conferência financeira simulada\n" + quote)
        snapshot = copy.deepcopy(SNAPSHOT)
        snapshot["lines"][0]["rule"]["section_ref"] = row["section"]
        response = {"status": "grounded",
                    "answer": ("A diferença ocorre porque o valor unitário reclamado excede o teto "
                               "fictício estabelecido, sendo aplicada a regra de cap de 1400 cêntimos "
                               "conforme definido em §2 — Conferência financeira simulada."),
                    "evidence": [{"chunk_id": 8, "quote": row["content"].replace("\n", r"\n")}]}
        self.policy.return_value = [row]
        self.read.return_value = snapshot
        self.generator.return_value = response
        result = self.run_agent()
        self.assertEqual(result["status"], "grounded", result)
        self.assertEqual(result["answer"], response["answer"])
        self.assertEqual(result["citations"][0]["quote"], row["content"])
        self.assertEqual(result["facts"], snapshot)

    def test_cap_alias_wrong_or_extra_amount_rejected(self):
        for answer in ("Aplica-se a regra de cap de 1200 cêntimos.",
                       "Aplica-se a regra de cap de 1400 cêntimos; o valor apurado é 1400 cêntimos.",
                       "Aplica-se o cap de 1400 cêntimos.",
                       "Aplica-se a regra de cap de 1400 cêntimos conforme §9."):
            with self.subTest(answer=answer):
                self.generator.return_value = dict(ANSWER, answer=answer)
                self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_cap_alias_requires_rule_and_documentary_evidence(self):
        response = dict(ANSWER, answer="Aplica-se a regra de cap de 1400 cêntimos.")
        self.generator.return_value = response
        for key, value in (("cap_cents",1200), ("version","1.0"), ("section_ref","§3")):
            with self.subTest(key=key):
                snapshot = copy.deepcopy(SNAPSHOT)
                snapshot["lines"][0]["rule"][key] = value
                self.read.return_value = snapshot
                self.assertEqual(self.run_agent()["reason"], "invalid_model_response")
        self.read.return_value = SNAPSHOT
        self.generator.return_value = dict(response,evidence=[{"chunk_id":8,"quote":"limita o valor unitário."}])
        self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_cap_alias_does_not_replace_literal_source_rule(self):
        row = dict(ROW, content="A regra de cap de 1400 cêntimos limita o valor unitário.")
        self.policy.return_value = [row]
        self.generator.return_value = dict(ANSWER, answer="Aplica-se a regra de cap de 1400 cêntimos.",
            evidence=[{"chunk_id":8,"quote":row["content"]}])
        self.assertEqual(self.run_agent()["reason"], "invalid_model_response")

    def test_full_source_chunk_at_size_bound(self):
        source = "a" * 1200
        self.assertEqual(verified_quote(source, source), source)

    def test_whitespace_normalization_and_crlf(self):
        source = "Primeira linha\nSegunda linha"
        for quote in ("Primeira linha  Segunda linha", r"Primeira linha\nSegunda linha",
                      r"Primeira linha\r\nSegunda linha"):
            with self.subTest(quote=quote):
                self.assertEqual(" ".join(verified_quote(quote, source).split()), " ".join(source.split()))

    def test_forged_long_quote_rejected(self):
        source = "Documento válido. " * 25
        for quote in (source + "Informação inventada.", source.replace("válido", "inválido", 1)):
            with self.subTest(quote=quote):
                with self.assertRaises(InvalidModelResponse):
                    verified_quote(quote, source)

    def test_escaped_newline_cannot_hide_fabrication(self):
        source = "Primeira linha\nSegunda linha"
        with self.assertRaises(InvalidModelResponse):
            verified_quote(r"Primeira linha\nLinha inventada", source)

    def test_oversized_source_rejected(self):
        with self.assertRaises(InvalidModelResponse):
            verified_quote("a" * 1201, "a" * 1201)

    def test_literal_backslash_preserved_when_present(self):
        source = r"Exemplo literal de linha: \n"
        self.assertEqual(verified_quote(source, source), source)

    def test_invalid_invoice_before_model(self):
        with self.assertRaises(BusinessError):
            run("REAL-1", "explica", get_model=self.model)
        self.model.assert_not_called()

if __name__ == "__main__":
    unittest.main(verbosity=2)
