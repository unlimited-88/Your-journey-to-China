const statuses = ["جديد", "قيد المراجعة", "تم التواصل", "مقبول", "مرفوض", "مكتمل"];
const encoder = new TextEncoder();

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...headers }
  });
}

function redirect(location, headers = {}) {
  return new Response(null, { status: 303, headers: { Location: location, ...headers } });
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  })[char]);
}

function base64UrlEncode(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function base64UrlDecode(value) {
  const base64 = value.replace(/-/g, "+").replace(/_/g, "/");
  const binary = atob(base64 + "=".repeat((4 - base64.length % 4) % 4));
  return Uint8Array.from(binary, (char) => char.charCodeAt(0));
}

async function hmacKey(secret) {
  if (!secret) throw new Error("SESSION_SECRET is not configured");
  return crypto.subtle.importKey("raw", encoder.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
}

async function makeSessionCookie(data, env, request) {
  const payload = base64UrlEncode(encoder.encode(JSON.stringify(data)));
  const signature = await crypto.subtle.sign("HMAC", await hmacKey(env.SESSION_SECRET), encoder.encode(payload));
  const secure = new URL(request.url).protocol === "https:" ? "; Secure" : "";
  return `travelt_session=${payload}.${base64UrlEncode(new Uint8Array(signature))}; HttpOnly; SameSite=Lax; Path=/${secure}`;
}

function readSessionCookie(request) {
  const cookie = request.headers.get("Cookie") || "";
  for (const part of cookie.split(";")) {
    const [name, ...valueParts] = part.trim().split("=");
    if (name === "travelt_session") return valueParts.join("=");
  }
  return "";
}

async function getSession(request, env) {
  const raw = readSessionCookie(request);
  if (!raw) return null;
  const separator = raw.lastIndexOf(".");
  if (separator < 1) return null;
  try {
    const payload = raw.slice(0, separator);
    const signature = base64UrlDecode(raw.slice(separator + 1));
    const valid = await crypto.subtle.verify("HMAC", await hmacKey(env.SESSION_SECRET), signature, encoder.encode(payload));
    if (!valid) return null;
    return JSON.parse(new TextDecoder().decode(base64UrlDecode(payload)));
  } catch {
    return null;
  }
}

async function parseBody(request) {
  const contentLength = Number(request.headers.get("Content-Length") || 0);
  if (contentLength > 16 * 1024) throw new Error("حجم الطلب أكبر من المسموح.");
  const text = await request.text();
  if (text.length > 16 * 1024) throw new Error("حجم الطلب أكبر من المسموح.");
  const contentType = request.headers.get("Content-Type") || "";
  if (contentType.includes("application/json")) {
    try {
      const body = JSON.parse(text);
      if (!body || typeof body !== "object" || Array.isArray(body)) throw new Error();
      return body;
    } catch {
      throw new Error("بيانات الطلب غير صالحة.");
    }
  }
  return Object.fromEntries(new URLSearchParams(text));
}

async function asset(request, env, filePath) {
  const url = new URL(request.url);
  url.pathname = filePath;
  return env.ASSETS.fetch(new Request(url, request));
}

function verifyCsrf(current, body) {
  return Boolean(current && body && typeof body.csrf === "string" && current.csrf === body.csrf);
}

function newCsrf() {
  return Array.from(crypto.getRandomValues(new Uint8Array(24)), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function serveAdmin(request, env) {
  const current = await getSession(request, env);
  if (!current?.isAdmin) return redirect("/admin/login");

  const result = await env.DB.prepare("SELECT * FROM travel_requests ORDER BY id DESC").all();
  const rows = result.results || [];
  const total = rows.length;
  const newCount = rows.filter((row) => row.status === "جديد").length;
  const doneCount = rows.filter((row) => row.status === "مكتمل").length;
  const tableRows = rows.map((row) => `
    <tr>
      <td>${row.id}</td><td>${escapeHtml(row.full_name)}</td><td>${escapeHtml(row.phone)}</td>
      <td>${escapeHtml(row.email || "-")}</td><td>${escapeHtml(row.trip_type)}</td>
      <td>${escapeHtml(row.destination || "-")}</td><td>${escapeHtml(row.travel_date || "-")}</td>
      <td>${row.travelers}</td><td>${escapeHtml(row.budget || "-")}</td>
      <td class="notes">${escapeHtml(row.notes || "-")}</td><td><span class="badge">${escapeHtml(row.status)}</span></td>
      <td>
        <form class="status-form" data-id="${row.id}">
          <input type="hidden" name="csrf" value="${escapeHtml(current.csrf)}">
          <select name="status">${statuses.map((status) =>
            `<option ${status === row.status ? "selected" : ""}>${status}</option>`
          ).join("")}</select>
          <button type="submit">حفظ</button>
        </form>
      </td>
    </tr>`).join("") || '<tr><td colspan="12">لا توجد طلبات حتى الآن.</td></tr>';

  const template = await asset(request, env, "/admin.html").then((response) => response.text());
  const html = template
    .replace("{{total}}", String(total))
    .replace("{{newCount}}", String(newCount))
    .replace("{{doneCount}}", String(doneCount))
    .replace("{{rows}}", tableRows);
  return new Response(html, { headers: { "Content-Type": "text/html; charset=utf-8" } });
}

async function handle(request, env) {
  const url = new URL(request.url);
  const { pathname } = url;

  if (pathname === "/") return asset(request, env, "/index.html");
  if (pathname === "/request") return asset(request, env, "/request.html");

  if (pathname === "/api/csrf") {
    const current = await getSession(request, env) || {};
    const csrf = current.csrf || newCsrf();
    return json({ csrf }, 200, { "Set-Cookie": await makeSessionCookie({ ...current, csrf }, env, request) });
  }

  if (pathname === "/api/submit" && request.method === "POST") {
    let body;
    try {
      body = await parseBody(request);
    } catch (error) {
      return json({ error: error.message }, 400);
    }
    const current = await getSession(request, env);
    if (!verifyCsrf(current, body)) return json({ error: "انتهت صلاحية الطلب. أعد تحميل الصفحة." }, 403);

    const clean = (value, limit) => String(value || "").trim().slice(0, limit);
    const fullName = clean(body.full_name, 100);
    const phone = clean(body.phone, 25);
    const email = clean(body.email, 120);
    const tripType = clean(body.trip_type, 80);
    const destination = clean(body.destination, 100);
    const travelDate = clean(body.travel_date, 10);
    const budget = clean(body.budget, 80);
    const notes = clean(body.notes, 2000);
    const travelers = Number.parseInt(body.travelers, 10);

    if (!fullName || !phone || !tripType || !Number.isInteger(travelers) || travelers < 1 || travelers > 50) {
      return json({ error: "يرجى التأكد من الاسم ورقم الهاتف ونوع الرحلة وعدد المسافرين." }, 400);
    }
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      return json({ error: "صيغة البريد الإلكتروني غير صحيحة." }, 400);
    }
    if (travelDate) {
      const today = new Date().toISOString().slice(0, 10);
      const validDate = /^\d{4}-\d{2}-\d{2}$/.test(travelDate)
        && !Number.isNaN(Date.parse(`${travelDate}T00:00:00Z`))
        && new Date(`${travelDate}T00:00:00Z`).toISOString().slice(0, 10) === travelDate;
      if (!validDate || travelDate < today) {
        return json({ error: "يرجى اختيار تاريخ اليوم أو تاريخ مستقبلي." }, 400);
      }
    }

    const createdAt = new Date().toISOString().replace("T", " ").slice(0, 16);
    const result = await env.DB.prepare(`
      INSERT INTO travel_requests
      (full_name, phone, email, trip_type, destination, travel_date, travelers, budget, notes, status, created_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'جديد', ?)
    `).bind(fullName, phone, email, tripType, destination || "لم يتم التحديد", travelDate, travelers, budget, notes, createdAt).run();
    return json({ id: Number(result.meta.last_row_id) });
  }

  if (pathname === "/admin/login" && request.method === "GET") {
    const current = await getSession(request, env);
    if (current?.isAdmin) return redirect("/admin");
    return asset(request, env, "/admin-login.html");
  }

  if (pathname === "/admin/login" && request.method === "POST") {
    if (!env.ADMIN_USERNAME || !env.ADMIN_PASSWORD) {
      return new Response("يجب ضبط ADMIN_USERNAME و ADMIN_PASSWORD كـ Worker secrets.", { status: 503 });
    }
    let body;
    try {
      body = await parseBody(request);
    } catch (error) {
      return new Response(error.message, { status: 400 });
    }
    const current = await getSession(request, env);
    if (!verifyCsrf(current, body)) return new Response("انتهت صلاحية الجلسة. أعد تحميل الصفحة.", { status: 403 });
    if (body.username !== env.ADMIN_USERNAME || body.password !== env.ADMIN_PASSWORD) {
      return new Response("اسم المستخدم أو كلمة المرور غير صحيحة.", { status: 401 });
    }
    const csrf = newCsrf();
    return redirect("/admin", {
      "Set-Cookie": await makeSessionCookie({ isAdmin: true, csrf }, env, request)
    });
  }

  if (pathname === "/admin" && request.method === "GET") return serveAdmin(request, env);

  if (pathname.startsWith("/api/admin/status/") && request.method === "POST") {
    const current = await getSession(request, env);
    if (!current?.isAdmin) return json({ error: "غير مصرح" }, 401);
    let body;
    try {
      body = await parseBody(request);
    } catch (error) {
      return json({ error: error.message }, 400);
    }
    if (!verifyCsrf(current, body)) return json({ error: "انتهت صلاحية الجلسة" }, 403);
    const id = Number(pathname.split("/").pop());
    if (!Number.isSafeInteger(id) || id < 1 || !statuses.includes(body.status)) {
      return json({ error: "بيانات التحديث غير صالحة." }, 400);
    }
    await env.DB.prepare("UPDATE travel_requests SET status = ? WHERE id = ?").bind(body.status, id).run();
    return json({ ok: true });
  }

  if (pathname === "/admin/logout") {
    const secure = url.protocol === "https:" ? "; Secure" : "";
    return redirect("/", {
      "Set-Cookie": `travelt_session=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0${secure}`
    });
  }

  return env.ASSETS.fetch(request);
}

export default {
  async fetch(request, env) {
    try {
      return await handle(request, env);
    } catch (error) {
      console.error("Worker request failed:", error);
      return json({ error: "حدث خطأ داخلي. يرجى المحاولة لاحقاً." }, 500);
    }
  }
};
