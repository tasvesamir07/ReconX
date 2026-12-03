import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const PUBLIC_ROUTES = ["/", "/login", "/register"];
const VIEWPORTS = [
  { name: "desktop", width: 1440, height: 900 },
  { name: "mobile", width: 360, height: 800 },
];

test.describe("Examiner audit: Dark & Light mode, responsive layout, and WCAG AA accessibility", () => {
  for (const vp of VIEWPORTS) {
    for (const route of PUBLIC_ROUTES) {
      test(`${route} (${vp.name} ${vp.width}px) passes layout, image, and axe checks in Dark & Light modes`, async ({
        page,
      }) => {
        const pageErrors: string[] = [];
        page.on("pageerror", (err) => pageErrors.push(err.message));

        await page.setViewportSize({ width: vp.width, height: vp.height });
        await page.goto(route, { waitUntil: "networkidle" });
        await expect(page.locator("body")).toBeVisible();

        // 1. Check horizontal overflow & broken images in Dark Mode
        const darkAudit = await page.evaluate(() => {
          const overflow =
            document.documentElement.scrollWidth > document.documentElement.clientWidth;
          const brokenImages = Array.from(document.querySelectorAll("img"))
            .filter((img) => !img.complete || img.naturalWidth === 0)
            .map((img) => img.src);
          return { overflow, brokenImages };
        });
        expect(darkAudit.overflow, "Horizontal overflow in Dark Mode").toBe(false);
        expect(darkAudit.brokenImages, "Broken images in Dark Mode").toEqual([]);

        const darkAxe = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
          .analyze();
        const darkCritical = darkAxe.violations.filter(
          (v) => v.impact === "serious" || v.impact === "critical"
        );
        expect(darkCritical, `Dark mode axe violations on ${route}`).toEqual([]);

        // 2. Toggle to Light Mode via visible theme toggle button (wait for React hydration)
        await expect(page.locator("html")).toHaveAttribute("data-theme-ready", "true");
        await expect(page.locator("html")).toHaveClass(/dark/);
        const toggleBtn = page.getByRole("button", { name: /switch to light mode/i }).first();
        await expect(toggleBtn).toBeVisible();
        await toggleBtn.click();
        await expect(page.locator("html")).toHaveClass(/light/);
        // Allow CSS transition-colors (150-300ms) to settle before computing contrast
        await page.waitForTimeout(350);

        const lightOverflow = await page.evaluate(
          () => document.documentElement.scrollWidth > document.documentElement.clientWidth
        );
        expect(lightOverflow, "Horizontal overflow in Light Mode").toBe(false);

        const lightAxe = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
          .analyze();
        const lightCritical = lightAxe.violations.filter(
          (v) => v.impact === "serious" || v.impact === "critical"
        );
        expect(lightCritical, `Light mode axe violations on ${route}`).toEqual([]);
        expect(pageErrors, `Uncaught page errors on ${route}`).toEqual([]);
      });
    }
  }

  test("Interactive controls work end-to-end (R-26 / R-35)", async ({ page }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    // Landing page: Docs tabs, FAQ accordion, Mobile drawer
    await page.setViewportSize({ width: 360, height: 800 });
    await page.goto("/", { waitUntil: "networkidle" });
    await expect(page.locator("html")).toHaveAttribute("data-theme-ready", "true");

    const menuToggle = page.getByRole("button", { name: /toggle navigation menu/i });
    await menuToggle.click();
    await expect(page.getByRole("link", { name: "Features" })).toBeVisible();
    await menuToggle.click();

    await page.getByRole("button", { name: "Python", exact: true }).click();
    await expect(page.getByText("import httpx")).toBeVisible();
    await page.getByRole("button", { name: "TypeScript", exact: true }).click();
    await expect(page.getByText("apiRequest<TelemetryReport>")).toBeVisible();

    const faq1 = page.getByRole("button", {
      name: /How does ReconX prevent testing out-of-scope targets/i,
    });
    const faq2 = page.getByRole("button", {
      name: /Does the AI scanner execute destructive exploits/i,
    });
    await expect(faq1).toHaveAttribute("aria-expanded", "true");
    await faq2.click();
    await expect(faq2).toHaveAttribute("aria-expanded", "true");
    await expect(faq1).toHaveAttribute("aria-expanded", "false");

    // Login page: preset fill & navigation
    await page.goto("/login", { waitUntil: "networkidle" });
    await expect(page.locator("main#main-content")).toBeVisible();
    const emailInput = page.getByLabel(/Email/i);
    await expect(emailInput).toHaveValue("");

    expect(pageErrors).toEqual([]);
  });
});
