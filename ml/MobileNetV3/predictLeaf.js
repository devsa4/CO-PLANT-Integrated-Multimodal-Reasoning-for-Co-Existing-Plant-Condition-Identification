// Pass a browser File or Blob. Use a same-origin proxy or supply the API origin.
export async function predictLeaf(file, apiOrigin = "", signal) {
  const form = new FormData();
  form.append("file", file, file.name || "leaf.jpg");
  const response = await fetch(apiOrigin.replace(/\/$/, "") + "/predict", {
    method: "POST",
    body: form,
    signal
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Leaf upload failed");
  }
  return { diagnosis: data.diagnosis, confidence: data.confidence };
}
