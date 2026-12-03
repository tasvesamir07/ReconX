import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { apiRequest, clearApiCache, ReconXApiError, API_BASE_URL } from "@/lib/api-client";

describe("apiRequest", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    clearApiCache();
    document.cookie = "reconx_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("caches GET responses for 6 seconds and invalidates on POST with CSRF header", async () => {
    let getCount = 0;
    let lastCsrfHeader: string | null = null;

    globalThis.fetch = vi.fn(async (_input, init) => {
      const method = (init?.method || "GET").toUpperCase();
      if (method === "GET") {
        getCount += 1;
        return new Response(JSON.stringify({ count: getCount }), {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }
      const headers = new Headers(init?.headers);
      lastCsrfHeader = headers.get("X-CSRF-Token");
      return new Response(JSON.stringify({ ok: true }), {
        status: 201,
        headers: { "content-type": "application/json" },
      });
    }) as typeof fetch;

    const first = await apiRequest<{ count: number }>("/scans");
    const second = await apiRequest<{ count: number }>("/scans");

    expect(first.count).toBe(1);
    expect(second.count).toBe(1);
    expect(globalThis.fetch).toHaveBeenCalledTimes(1);

    document.cookie = "reconx_csrf=csrf-token-123; path=/";
    await apiRequest("/scans", { method: "POST", body: JSON.stringify({}) });

    expect(lastCsrfHeader).toBe("csrf-token-123");

    const third = await apiRequest<{ count: number }>("/scans");
    expect(third.count).toBe(2);
    expect(API_BASE_URL).toContain("/api/v1");
  });

  it("maps structured API errors into ReconXApiError", async () => {
    globalThis.fetch = vi.fn(async () => {
      return new Response(
        JSON.stringify({
          error: { code: "POLICY_DENIED", message: "Target is not in scope" },
        }),
        { status: 403, headers: { "content-type": "application/json" } }
      );
    }) as typeof fetch;

    await expect(apiRequest("/fail")).rejects.toMatchObject({
      name: "ReconXApiError",
      statusCode: 403,
      code: "POLICY_DENIED",
      message: "Target is not in scope",
    });

    try {
      await apiRequest("/fail");
    } catch (err) {
      expect(err).toBeInstanceOf(ReconXApiError);
    }
  });
});
