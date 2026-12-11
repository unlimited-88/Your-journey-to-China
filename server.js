const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const { DatabaseSync } = require("node:sqlite");

const root = __dirname;
const publicDir = path.join(root, "public");
const dbFile = process.env.TRAVEL_DB || path.join(root, "travel.db");
const secret = process.env.SECRET_KEY || "CHANGE_THIS_SECRET_KEY_BEFORE_PUBLISHING";
const adminUsername = process.env.ADMIN_USERNAME || "admin";
const adminPassword = process.env.ADMIN_PASSWORD || "ChangeMe123!";
const db = new DatabaseSync(dbFile);

db.exec(`
  CREATE TABLE IF NOT EXISTS travel_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    email TEXT,
    trip_type TEXT NOT NULL,
    destination TEXT,
    travel_date TEXT,
    travelers INTEGER NOT NULL,
    budget TEXT,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'جديد',
    created_at TEXT NOT NULL
  )
`);

const mimeTypes = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".mp4": "video/mp4",
  ".svg": "image/svg+xml"
};

function sign(value) {
  return crypto.createHmac("sha256", secret).update(value).digest("hex");
}

function setCookie(res, name, value, options = "") {
  res.setHeader("Set-Cookie", `${name}=${encodeURIComponent(value)}; HttpOnly; SameSite=Lax; Path=/${options}`);
}

function readCookies(req) {
  return Object.fromEntries(
    (req.headers.cookie || "").split(";").filter(Boolean).map((part) => {
      const index = part.indexOf("=");
      const key = part.slice(0, index).trim();
      const value = part.slice(index + 1).trim();
      return [key, decodeURIComponent(value)];
    })
  );
}

function session(req) {
  const cookies = readCookies(req);
  const raw = cookies.travelt_session;
  if (!raw) return null;
  const separator = raw.lastIndexOf(".");
  if (separator < 0) return null;
  const payload = raw.slice(0, separator);
  const signature = raw.slice(separator + 1);
  const expected = sign(payload);
  if (signature.length !== expected.length) return null;
  if (!crypto.timingSafeEqual(Buffer.from(signature), Buffer.from(expected))) return null;
  try {
    return JSON.parse(Buffer.from(payload, "base64url").toString("utf8"));
  } catch {
    return null;
  }
}

function createSession(res, data) {
  const payload = Buffer.from(JSON.stringify(data)).toString("base64url");
  setCookie(res, "travelt_session", `${payload}.${sign(payload)}`);
  return data;
}

function parseBody(req) {
  return new Promise((resolve, reject) => {
    let body = "";
    req.on("data", (chunk) => {
      body += chunk;
      if (body.length > 1024 * 1024) reject(new Error("Payload too large"));
    });
    req.on("end", () => {
      const contentType = req.headers["content-type"] || "";
      if (contentType.includes("application/json")) {
        try { resolve(JSON.parse(body)); } catch { reject(new Error("Invalid JSON")); }
        return;
      }
      resolve(Object.fromEntries(new URLSearchParams(body)));
    });
  });
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  })[char]);
}

function sendFile(res, filePath, status = 200) {
  fs.readFile(filePath, (error, data) => {
    if (error) {
      res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Not found");
      return;
    }
    res.writeHead(status, { "Content-Type": mimeTypes[path.extname(filePath).toLowerCase()] || "application/octet-stream" });
    res.end(data);
  });
}

function isAdmin(req) {
  const current = session(req);
  return Boolean(current && current.isAdmin);
}

function verifyCsrf(req, body) {
  const current = session(req);
  return Boolean(current && body.csrf && current.csrf === body.csrf);
}

function redirect(res, location) {
  res.writeHead(302, { Location: location });
  res.end();
}

function newCsrf() {
  return crypto.randomBytes(24).toString("hex");
}

function publicPage(name) {
  return path.join(publicDir, name);
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || "localhost"}`);
  const pathname = url.pathname;

  if (pathname.startsWith("/static/")) {
    const requested = path.resolve(root, "." + pathname);
    if (!requested.startsWith(path.join(root, "static") + path.sep)) {
      res.writeHead(403);
      res.end();
      return;
    }
    sendFile(res, requested);
    return;
  }

  if (pathname === "/") {
    sendFile(res, publicPage("index.html"));
    return;
  }

  if (pathname === "/request") {
    sendFile(res, publicPage("request.html"));
    return;
  }

  if (pathname === "/api/csrf") {
    const current = session(req) || {};
    const csrf = current.csrf || newCsrf();
    createSession(res, { ...current, csrf });
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ csrf }));
    return;
  }

  if (pathname === "/api/submit" && req.method === "POST") {
    try {
      const body = await parseBody(req);
      if (!verifyCsrf(req, body)) {
        res.writeHead(403, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: "انتهت صلاحية الطلب. أعد تحميل الصفحة." }));
        return;
      }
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
        res.writeHead(400, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: "يرجى التأكد من الاسم ورقم الهاتف ونوع الرحلة وعدد المسافرين." }));
        return;
      }
      if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        res.writeHead(400, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: "صيغة البريد الإلكتروني غير صحيحة." }));
        return;
      }
      if (travelDate) {
        const today = new Date().toISOString().slice(0, 10);
        if (!/^\d{4}-\d{2}-\d{2}$/.test(travelDate) || travelDate < today) {
          res.writeHead(400, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ error: "يرجى اختيار تاريخ اليوم أو تاريخ مستقبلي." }));
          return;
        }
      }
      const createdAt = new Date().toISOString().replace("T", " ").slice(0, 16);
      const result = db.prepare(`
        INSERT INTO travel_requests
        (full_name, phone, email, trip_type, destination, travel_date, travelers, budget, notes, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'جديد', ?)
      `).run(fullName, phone, email, tripType, destination || "لم يتم التحديد", travelDate, travelers, budget, notes, createdAt);
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ id: Number(result.lastInsertRowid) }));
    } catch (error) {
      res.writeHead(400, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: error.message }));
    }
    return;
  }

  if (pathname === "/admin/login") {
    if (req.method === "POST") {
      try {
        const body = await parseBody(req);
        if (!verifyCsrf(req, body)) {
          sendFile(res, publicPage("admin-login.html"), 403);
          return;
        }
        if (body.username === adminUsername && body.password === adminPassword) {
          const csrf = newCsrf();
          createSession(res, { isAdmin: true, csrf });
          redirect(res, "/admin");
          return;
        }
      } catch {}
      sendFile(res, publicPage("admin-login.html"));
      return;
    }
    if (isAdmin(req)) return redirect(res, "/admin");
    sendFile(res, publicPage("admin-login.html"));
    return;
  }

  if (pathname === "/admin") {
    if (!isAdmin(req)) return redirect(res, "/admin/login");
    const rows = db.prepare("SELECT * FROM travel_requests ORDER BY id DESC").all();
    const total = rows.length;
    const newCount = rows.filter((row) => row.status === "جديد").length;
    const doneCount = rows.filter((row) => row.status === "مكتمل").length;
    const current = session(req);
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
            <select name="status">${["جديد", "قيد المراجعة", "تم التواصل", "مقبول", "مرفوض", "مكتمل"].map((status) =>
              `<option ${status === row.status ? "selected" : ""}>${status}</option>`
            ).join("")}</select>
            <button type="submit">حفظ</button>
          </form>
        </td>
      </tr>`).join("") || '<tr><td colspan="12">لا توجد طلبات حتى الآن.</td></tr>';

    fs.readFile(publicPage("admin.html"), "utf8", (error, template) => {
      if (error) { res.writeHead(404); res.end(); return; }
      const html = template
        .replace("{{total}}", String(total))
        .replace("{{newCount}}", String(newCount))
        .replace("{{doneCount}}", String(doneCount))
        .replace("{{csrf}}", escapeHtml(current.csrf))
        .replace("{{rows}}", tableRows);
      res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
      res.end(html);
    });
    return;
  }

  if (pathname.startsWith("/api/admin/status/") && req.method === "POST") {
    if (!isAdmin(req)) {
      res.writeHead(401, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: "غير مصرح" }));
      return;
    }
    try {
      const body = await parseBody(req);
      if (!verifyCsrf(req, body)) {
        res.writeHead(403, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: "انتهت صلاحية الجلسة" }));
        return;
      }
      const id = Number(pathname.split("/").pop());
      const allowed = ["جديد", "قيد المراجعة", "تم التواصل", "مقبول", "مرفوض", "مكتمل"];
      if (!allowed.includes(body.status)) throw new Error("حالة غير صالحة");
      db.prepare("UPDATE travel_requests SET status = ? WHERE id = ?").run(body.status, id);
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ ok: true }));
    } catch (error) {
      res.writeHead(400, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: error.message }));
    }
    return;
  }

  if (pathname === "/admin/logout") {
    setCookie(res, "travelt_session", "", "; Max-Age=0");
    redirect(res, "/");
    return;
  }

  if (pathname.startsWith("/css/") || pathname.startsWith("/js/")) {
    sendFile(res, path.join(publicDir, pathname.slice(1)));
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
  res.end("Not found");
});

const port = Number(process.env.PORT || 5000);
server.listen(port, "127.0.0.1", () => {
  console.log(`Travelt TO China running at http://127.0.0.1:${port}`);
});
