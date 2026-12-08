import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";

import { DocumentsView } from "./documents-view";
import { KnowledgeSearch } from "./knowledge-search";

const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};
const DOC = {
  id: "11111111-1111-4111-8111-111111111111",
  title: "Handbook",
  source_type: "text",
  filename: null,
  content_type: "text/plain",
  size_bytes: 2048,
  status: "ready",
  chunk_count: 2,
  error: null,
  created_by: { id: USER.id, full_name: USER.full_name },
  created_at: "2026-12-02T09:00:00Z",
};

function mockApi(documents: unknown[] = [DOC]) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = new URL(String(input), "http://x");
    const path = url.pathname.replace("/api/v1", "");
    if (path === "/knowledge/documents" && (init?.method ?? "GET") === "GET") {
      return Promise.resolve(Response.json(documents));
    }
    if (path === "/knowledge/search") {
      return Promise.resolve(
        Response.json({
          query: url.searchParams.get("q"),
          mode: "full_text",
          match: "any",
          hits: [
            {
              document_id: DOC.id,
              document_title: "Handbook",
              position: 0,
              citation: "Handbook, section 1",
              snippet: "Customers may request a [[[refund]]] within 30 days <b>bold</b>",
              content: "",
              rank: 0.5,
            },
          ],
        }),
      );
    }
    if (path === "/knowledge/documents/upload") {
      return Promise.resolve(Response.json({ ...DOC, title: "faq" }, { status: 201 }));
    }
    return Promise.resolve(Response.json({}, { status: 404 }));
  });
}

function renderInSession(ui: ReactNode, role: ActiveOrganization["role"] = "admin") {
  const organization: ActiveOrganization = { id: "o", name: "Acme", slug: "acme", role };
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <SessionProvider value={{ user: USER, organization }}>{ui}</SessionProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("KnowledgeSearch", () => {
  it("says it is keyword search and shows cited, highlighted results as text", async () => {
    mockApi();
    const user = userEvent.setup();
    const { container } = renderInSession(<KnowledgeSearch />);
    expect(screen.getByText(/semantic\) search needs an embeddings provider/i)).toBeInTheDocument();

    await user.type(screen.getByRole("textbox", { name: /search the knowledge base/i }), "refund");
    await user.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByText("Handbook, section 1")).toBeInTheDocument();
    expect(screen.getByText(/showing sections with any of them/i)).toBeInTheDocument();
    expect(container.querySelector("mark")?.textContent).toBe("refund");
    // Document content is never interpreted as HTML.
    expect(container.querySelector("b")).toBeNull();
    expect(screen.getByText(/<b>bold<\/b>/)).toBeInTheDocument();
  });

  it("points to Documents when the knowledge base is empty", async () => {
    mockApi([]);
    renderInSession(<KnowledgeSearch />);
    expect(await screen.findByText("Your knowledge base is empty")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /add documents/i })).toHaveAttribute(
      "href",
      "/knowledge/documents",
    );
  });
});

describe("DocumentsView", () => {
  it("lists documents and refuses unsupported files before uploading", async () => {
    const fetchMock = mockApi();
    const user = userEvent.setup({ applyAccept: false });
    renderInSession(<DocumentsView />);
    expect(await screen.findByText("Handbook")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /delete handbook/i })).toBeInTheDocument();

    const input = screen.getByLabelText(/choose a file to upload/i);
    await user.upload(input, new File(["PK"], "deck.pptx", { type: "application/octet-stream" }));
    expect(screen.getByText(/paste the text instead/i)).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/upload"))).toBe(false);

    await user.upload(input, new File(["# FAQ"], "faq.md", { type: "text/markdown" }));
    expect(await screen.findByText('Added "faq".')).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([u]) => String(u).includes("/upload"));
    expect(String(call?.[0])).toContain("filename=faq.md");
  });

  it("hides adding and deleting from viewers", async () => {
    mockApi();
    renderInSession(<DocumentsView />, "viewer");
    expect(await screen.findByText("Handbook")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /delete/i })).not.toBeInTheDocument();
    expect(screen.queryByText("Paste text")).not.toBeInTheDocument();
  });
});
