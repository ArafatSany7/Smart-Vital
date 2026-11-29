import { cookies } from "next/headers";
import type { NextRequest } from "next/server";

const SESSION_COOKIE = "smartvitals_session";
const TIMEOUT_MS = 10_000;
const MAX_BODY = 20_000;
const ID = "[A-Za-z0-9_-]{1,16}";

const ALLOWED: Record<string, RegExp[]> = {
  GET: [
    /^health$/,
    /^me$/,
    /^patients$/,
    new RegExp(`^patients/${ID}$`),
    new RegExp(`^patients/${ID}/(readings|alerts|thresholds)$`),
    /^alerts$/,
    /^feed$/,
    /^feed\/recent$/,
  ],
  POST: [
    /^auth\/login$/,
    /^auth\/logout$/,
    new RegExp(`^patients/${ID}/deteriorate$`),
    /^alerts\/\d{1,12}\/acknowledge$/,
  ],
  PUT: [new RegExp(`^patients/${ID}/thresholds$`)],
  DELETE: [new RegExp(`^patients/${ID}/thresholds$`)],
};

const NO_STORE = { "Cache-Control": "no-store" };

function reply(status: number, detail: string): Response {
  return Response.json({ detail }, { status, headers: NO_STORE });
}

function fromDashboard(request: NextRequest): boolean {
  const origin = request.headers.get("origin");
  if (origin === null) return request.method === "GET";
  try {
    return new URL(origin).host === request.headers.get("host");
  } catch {
    return false;
  }
}

function overHttps(request: NextRequest): boolean {
  return (
    request.nextUrl.protocol === "https:" || request.headers.get("x-forwarded-proto") === "https"
  );
}

async function handle(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> },
): Promise<Response> {
  const apiOrigin = process.env.SMARTVITALS_API_URL;
  if (!apiOrigin) return reply(404, "This dashboard is not connected to the Smart Vitals API");

  const path = (await params).path.join("/");
  if (!(ALLOWED[request.method] ?? []).some((pattern) => pattern.test(path))) {
    return reply(404, "Not found");
  }
  if (!fromDashboard(request)) return reply(403, "Requests must come from the dashboard itself");

  const body = request.method === "POST" || request.method === "PUT" ? await request.text() : "";
  if (body.length > MAX_BODY) return reply(413, "Request too large");

  const jar = await cookies();
  const token = jar.get(SESSION_COOKIE)?.value;
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body) headers["Content-Type"] = "application/json";
  if (token && path !== "auth/login") headers.Authorization = `Bearer ${token}`;

  let upstream: Response;
  try {
    upstream = await fetch(new URL(`/${path}${request.nextUrl.search}`, apiOrigin), {
      method: request.method,
      headers,
      body: body || undefined,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    return reply(503, "The Smart Vitals service cannot be reached");
  }

  if (path === "auth/login" && upstream.ok) {
    const data = (await upstream.json()) as { token: string; expires_at: string; clinician: unknown };
    jar.set(SESSION_COOKIE, data.token, {
      httpOnly: true,
      sameSite: "strict",
      path: "/api",
      secure: overHttps(request),
      expires: new Date(data.expires_at),
    });
    return Response.json({ clinician: data.clinician, expires_at: data.expires_at }, { headers: NO_STORE });
  }

  if (path === "auth/logout" || upstream.status === 401) {
    jar.set(SESSION_COOKIE, "", { httpOnly: true, sameSite: "strict", path: "/api", maxAge: 0 });
  }
  if (path === "auth/logout" || upstream.status === 204) {
    return new Response(null, { status: 204, headers: NO_STORE });
  }

  return new Response(await upstream.text(), {
    status: upstream.status,
    headers: {
      ...NO_STORE,
      "Content-Type": upstream.headers.get("content-type") ?? "application/json",
    },
  });
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const DELETE = handle;
