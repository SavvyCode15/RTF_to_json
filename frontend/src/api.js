const API_ROOT = '/api';

async function handleResponse(res) {
  let data = null;
  try {
    data = await res.json();
  } catch (_err) {
    data = null;
  }
  if (!res.ok) {
    const message =
      data?.detail ||
      data?.error ||
      `Request failed (${res.status}) at ${res.url}`;
    throw new Error(message);
  }
  return data;
}

export async function parseSingle({ file, apiKey }) {
  const form = new FormData();
  form.append('file', file);
  if (apiKey) form.append('api_key', apiKey);

  const res = await fetch(`${API_ROOT}/parse-single`, {
    method: 'POST',
    body: form,
  });
  return handleResponse(res);
}

export async function parseBulk({ files, apiKey }) {
  const form = new FormData();
  files.forEach((file) => form.append('files', file));
  if (apiKey) form.append('api_key', apiKey);

  const res = await fetch(`${API_ROOT}/parse-bulk`, {
    method: 'POST',
    body: form,
  });
  return handleResponse(res);
}
