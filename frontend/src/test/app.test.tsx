import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CitationList, AnswerText } from "../pages/Chat";
import { EvalTable } from "../pages/Evaluation";
import Login from "../pages/Login";

vi.mock("../auth", () => ({ useAuth: () => ({ login: vi.fn().mockRejectedValue(new Error("invalid credentials")) }) }));

describe("CiteLens UI", () => {
  it("shows an error on failed login", async () => {
    render(<Login />);
    expect(screen.getByRole("heading")).toHaveTextContent("Sign in to CiteLens");
    await userEvent.type(screen.getByLabelText(/email/i), "a@b.co");
    await userEvent.type(screen.getByLabelText(/password/i), "wrongwrong");
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("invalid credentials");
  });

  it("warns about conflicting sources and treats text as data", () => {
    render(<AnswerText reply={{ answer: "<script>bad</script> [1]", warnings: ["Possible conflict"],
      citations: [], abstained: false, conversation_id: "a", message_id: "b", latency_ms: 5, llm: "test", reason: null }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Possible conflict");
    expect(screen.getByText(/<script>/)).toBeInTheDocument();
  });

  it("renders citations with document and page", () => {
    render(<CitationList citations={[{ marker: 1, chunk_id: "c1", document_id: "d", document_name: "3M_2018_10K.pdf", page: 60, quote: "Purchases of PP&E", section: null }]} />);
    expect(screen.getByText(/3M_2018_10K.pdf · page 60/)).toBeInTheDocument();
  });

  it("renders only measured evaluation numbers and notes skipped modes", () => {
    render(<EvalTable run={{ id: "1", status: "COMPLETED", config: {}, notes: "n", created_at: "", metrics: {
      embedder: "hashing-v1", reranker: "none", questions_evaluated: 3, questions_total: 150, metric_definition: "page-level",
      modes: { dense: { "recall@3": 0.5, "recall@5": 0.6, "recall@10": 0.7, mrr: 0.4, "ndcg@10": 0.45 }, hybrid_rerank: { status: "skipped: no reranker configured" } } } }} />);
    expect(screen.getByText("0.45")).toBeInTheDocument();
    expect(screen.getByText(/skipped: no reranker/)).toBeInTheDocument();
  });
});
