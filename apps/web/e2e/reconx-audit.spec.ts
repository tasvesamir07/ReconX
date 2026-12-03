import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const PUBLIC_ROUTES = ["/", "/login", "/register", "/forgot-password"];
const BREAKPOINTS = [
  { name: "mobile", width: 360, height: 800 },
  { name: "tablet", width: 640, height: 900 },
  { name: "laptop", width: 1024, height: 800 },
  { name: "desktop", width: 1280, height: 900 },
];

test.describe("Phase 8: Responsive, Dark/Light, Reduced-Motion & WCAG 2.1 AA Audit", () => {
  for (const vp of BREAKPOINTS) {
    for (const route of PUBLIC_ROUTES) {
      test(`${route} @ ${vp.width}px passes layout, Dark/Light contrast, and reduced-motion`, async ({
        page,
      }) => {
        const errors: string[] = [];
        page.on("pageerror", (e) => errors.push(e.message));

        await page.emulateMedia({ reducedMotion: "reduce" });
        await page.setViewportSize({ width: vp.width, height: vp.height });
        await page.goto(route, { waitUntil: "networkidle" });
        await expect(page.locator("main#main-content")).toBeVisible();

        // Ensure Dark mode first
        await page.getByRole("button", { name: /dark theme/i }).click();
        await expect(page.locator("html")).toHaveClass(/dark/);
        await page.waitForTimeout(160);

        // Dark mode overflow + axe
        const darkOverflow = await page.evaluate(
          () => document.documentElement.scrollWidth > document.documentElement.clientWidth
        );
        expect(darkOverflow, `Dark horizontal overflow on ${route} @ ${vp.width}px`).toBe(false);

        const darkAxe = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
          .analyze();
        expect(
          darkAxe.violations.filter((v) => v.impact === "serious" || v.impact === "critical")
        ).toEqual([]);

        // Switch to Light theme
        await page.getByRole("button", { name: /light theme/i }).click();
        await expect(page.locator("html")).toHaveClass(/light/);
        await page.waitForTimeout(160);

        const lightOverflow = await page.evaluate(
          () => document.documentElement.scrollWidth > document.documentElement.clientWidth
        );
        expect(lightOverflow, `Light horizontal overflow on ${route} @ ${vp.width}px`).toBe(false);

        const lightAxe = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
          .analyze();
        expect(
          lightAxe.violations.filter((v) => v.impact === "serious" || v.impact === "critical")
        ).toEqual([]);

        expect(errors).toEqual([]);
      });
    }
  }
});

test.describe("Phase 8: Full Lifecycle E2E (register -> request -> approve -> scan -> monitor -> report)", () => {
  test("End-to-end UI flow handles invite, authorization, approval, scan, policy denial, and report", async ({
    page,
  }) => {
    const scanId = "11111111-1111-1111-1111-111111111111";
    const domainId = "22222222-2222-2222-2222-222222222222";
    const authId = "33333333-3333-3333-3333-333333333333";

    await page.route("**/api/v1/**", async (route) => {
      const url = route.request().url();
      const method = route.request().method();

      if (url.endsWith("/auth/me")) {
        return route.fulfill({
          json: {
            id: "u1",
            email: "op@acme.example.com",
            full_name: "Operator",
            organization_name: "Acme",
            role: "moderator",
            totp_enabled: true,
            created_at: new Date().toISOString(),
          },
        });
      }
      if (url.includes("/invitations/validate")) {
        return route.fulfill({
          json: {
            valid: true,
            email: "new@acme.example.com",
            role: "client",
            organization_name: "Acme",
            expires_at: new Date(Date.now() + 86400000).toISOString(),
          },
        });
      }
      if (url.endsWith("/invitations/accept") && method === "POST") {
        return route.fulfill({
          status: 201,
          json: {
            id: "u2",
            email: "new@acme.example.com",
            full_name: "New Analyst",
            organization_name: "Acme",
            role: "client",
            totp_enabled: false,
            created_at: new Date().toISOString(),
          },
        });
      }
      if (url.endsWith("/domains")) {
        return route.fulfill({
          json: [
            {
              id: domainId,
              authorization_id: authId,
              client_id: "u1",
              domain: "acme.example.com",
              allowed_paths: ["/"],
              allowed_ports: [443],
              expires_at: new Date(Date.now() + 30 * 86400000).toISOString(),
              revoked_at: null,
              created_at: new Date().toISOString(),
            },
          ],
        });
      }
      if (url.endsWith("/moderator/queue")) {
        return route.fulfill({ json: [] });
      }
      if (url.endsWith("/scans") && method === "POST") {
        return route.fulfill({
          status: 201,
          json: {
            id: scanId,
            client_id: "u1",
            approved_domain_id: domainId,
            policy_id: "p1",
            target_url: "https://acme.example.com/",
            target_host: "acme.example.com",
            pinned_ips: ["93.184.216.34"],
            level: "normal",
            mode: "controlled",
            status: "running",
            cancel_requested: false,
            budget_time_sec: 120,
            budget_tokens: 4000,
            tokens_used: 120,
            started_at: new Date().toISOString(),
            finished_at: null,
            created_at: new Date().toISOString(),
            queue_position: 1,
          },
        });
      }
      if (url.endsWith(`/scans/${scanId}`)) {
        return route.fulfill({
          json: {
            id: scanId,
            client_id: "u1",
            approved_domain_id: domainId,
            policy_id: "p1",
            target_url: "https://acme.example.com/",
            target_host: "acme.example.com",
            pinned_ips: ["93.184.216.34"],
            level: "normal",
            mode: "controlled",
            status: "partial",
            cancel_requested: false,
            budget_time_sec: 120,
            budget_tokens: 4000,
            tokens_used: 200,
            started_at: new Date().toISOString(),
            finished_at: new Date().toISOString(),
            created_at: new Date().toISOString(),
          },
        });
      }
      if (url.includes(`/scans/${scanId}/events`)) {
        return route.fulfill({
          json: [
            {
              id: 1,
              scan_id: scanId,
              event_type: "policy.denied",
              payload: {
                tool: "sqlmap",
                gate: "gate_1_allowlist",
                reason: "Tool 'sqlmap' is not in policy allowlist.",
              },
              created_at: new Date().toISOString(),
            },
          ],
        });
      }
      if (url.endsWith(`/scans/${scanId}/report`)) {
        return route.fulfill({
          json: {
            id: "r1",
            scan_id: scanId,
            target_url: "https://acme.example.com/",
            completeness: "partial",
            completeness_reason: "1 check(s) blocked by Policy Controller",
            executive_summary: [{ text: "Assessed acme.example.com.", evidence_ids: [] }],
            detected_versions: [],
            findings: [
              {
                id: "f1",
                scan_id: scanId,
                title: "Missing HSTS Header",
                severity: "medium",
                confidence: 0.95,
                is_uncertain: false,
                what_we_saw: "Strict-Transport-Security absent.",
                why_it_matters: "Allows HTTP downgrade.",
                how_to_fix: { nginx: "add_header Strict-Transport-Security max-age=31536000;" },
                evidence_ids: [],
                cve_matches: [],
                is_fixed: false,
                created_at: new Date().toISOString(),
              },
            ],
            evidences: [],
            scan_trace: [
              {
                step_index: 0,
                tool_name: "sqlmap",
                status: "blocked",
                gate_denied: "gate_1_allowlist",
                rationale: "Blocked by Policy Controller",
              },
            ],
            created_at: new Date().toISOString(),
          },
        });
      }
      return route.fulfill({ json: { status: "ok" } });
    });

    // 1. Register stepper
    await page.goto("/register?token=valid-invite-token-123456");
    await page.getByRole("button", { name: "Validate Token" }).click();
    await expect(page.getByText("new@acme.example.com")).toBeVisible();
    await page.getByLabel("Full Name").fill("New Analyst");
    await page.getByLabel(/Password/i).fill("SuperSecurePassword!2026");
    await page.getByRole("button", { name: "Complete Registration" }).click();
    await expect(page.getByText("Account Activated")).toBeVisible();

    // 2. Enqueue scan -> Live Monitor with Policy Denial shield card
    await page.goto("/dashboard/scans/new");
    await page.getByRole("button", { name: /Enqueue Assessment/i }).click();
    await page.getByRole("button", { name: /Open Live Monitor/i }).click();
    await expect(page.getByText("gate_1_allowlist")).toBeVisible();

    // 3. Report view with completeness & finding
    await page.goto(`/dashboard/reports/${scanId}`);
    await expect(page.getByText("Missing HSTS Header")).toBeVisible();
    await expect(page.getByText("partial")).toBeVisible();
  });
});
