async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, options);
  if (!res.ok) {
    let detail = `Request failed (${res.status}).`;
    try {
      const body = await res.json();
      if (body.detail) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      /* response had no JSON body */
    }
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const listDocuments = () => request("/documents");

export const getDocument = (id) => request(`/documents/${id}`);

export const deleteDocument = (id) => request(`/documents/${id}`, { method: "DELETE" });

export const uploadDocument = (file) => {
  const form = new FormData();
  form.append("file", file);
  return request("/upload", { method: "POST", body: form });
};

export const askQuestion = (docId, question) =>
  request("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ doc_id: docId, question }),
  });

export const summarizeDocument = (id) => request(`/summarize/${id}`, { method: "POST" });

export const generateBrief = (id) => request(`/brief/${id}`, { method: "POST" });

export const compareDocuments = (docAId, docBId) =>
  request("/compare", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ doc_a_id: docAId, doc_b_id: docBId }),
  });