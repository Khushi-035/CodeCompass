import { cookies } from "next/headers";
import { getBackendUrl } from "@/lib/backend-url";

// Leave enough time for backend operations such as repository source
// validation, while still returning a useful response if the backend hangs.
const UPSTREAM_TIMEOUT_MS = 150_000;

function getBackendBaseUrl(): string {
  return getBackendUrl();
}

function buildUpstreamUrl(pathParts: string[], request: Request): string {
  const base = getBackendBaseUrl();
  const url = new URL(request.url);
  const suffix = pathParts.map((part) => encodeURIComponent(part)).join("/");
  const search = url.search || "";
  return `${base}/${suffix}${search}`;
}

function shouldForwardBody(method: string): boolean {
  const upper = method.toUpperCase();
  return upper !== "GET" && upper !== "HEAD";
}

async function proxyToBackend(pathParts: string[], request: Request): Promise<Response> {
  const targetUrl = buildUpstreamUrl(pathParts, request);

  const outgoingHeaders = new Headers();
  const incomingHeaders = request.headers;

  const contentType = incomingHeaders.get("content-type");
  if (contentType) {
    outgoingHeaders.set("content-type", contentType);
  }

  const accept = incomingHeaders.get("accept");
  if (accept) {
    outgoingHeaders.set("accept", accept);
  }

  const requestId = incomingHeaders.get("x-request-id");
  if (requestId) {
    outgoingHeaders.set("x-request-id", requestId);
  }

  const explicitAuth = incomingHeaders.get("authorization");
  if (explicitAuth) {
    outgoingHeaders.set("authorization", explicitAuth);
  } else {
    const token = (await cookies()).get("cc_token")?.value;
    if (token) {
      outgoingHeaders.set("authorization", `Bearer ${token}`);
    }
  }

  let body: ArrayBuffer | undefined;
  if (shouldForwardBody(request.method)) {
    body = await request.arrayBuffer();
  }

  let upstreamResponse: Response;
  try {
    upstreamResponse = await fetch(targetUrl, {
      method: request.method,
      headers: outgoingHeaders,
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
    });
  } catch (error) {
    const timedOut = error instanceof Error && error.name === "TimeoutError";
    return Response.json(
      {
        success: false,
        data: null,
        error: timedOut ? "Upstream backend request timed out" : "Upstream backend unavailable",
        status: timedOut ? 504 : 503,
        message: timedOut
          ? `The backend did not respond within ${UPSTREAM_TIMEOUT_MS / 1000} seconds.`
          : error instanceof Error ? error.message : "Backend request failed",
      },
      { status: timedOut ? 504 : 503 }
    );
  }

  const responseHeaders = new Headers();
  const passthroughHeaders = [
    "content-type",
    "cache-control",
    "x-request-id",
    "x-accel-buffering",
  ];
  for (const header of passthroughHeaders) {
    const value = upstreamResponse.headers.get(header);
    if (value) {
      responseHeaders.set(header, value);
    }
  }

  return new Response(upstreamResponse.body, {
    status: upstreamResponse.status,
    headers: responseHeaders,
  });
}

type RouteContext = {
  params: Promise<unknown>;
};

function extractPathSegments(params: unknown): string[] {
  if (!params || typeof params !== "object") {
    return [];
  }

  const candidate = (params as { path?: unknown }).path;
  if (Array.isArray(candidate)) {
    return candidate.filter((part): part is string => typeof part === "string");
  }

  return [];
}

export async function GET(request: Request, context: RouteContext): Promise<Response> {
  const path = extractPathSegments(await context.params);
  return proxyToBackend(path, request);
}

export async function POST(request: Request, context: RouteContext): Promise<Response> {
  const path = extractPathSegments(await context.params);
  return proxyToBackend(path, request);
}

export async function PUT(request: Request, context: RouteContext): Promise<Response> {
  const path = extractPathSegments(await context.params);
  return proxyToBackend(path, request);
}

export async function PATCH(request: Request, context: RouteContext): Promise<Response> {
  const path = extractPathSegments(await context.params);
  return proxyToBackend(path, request);
}

export async function DELETE(request: Request, context: RouteContext): Promise<Response> {
  const path = extractPathSegments(await context.params);
  return proxyToBackend(path, request);
}

export async function OPTIONS(request: Request, context: RouteContext): Promise<Response> {
  const path = extractPathSegments(await context.params);
  return proxyToBackend(path, request);
}
