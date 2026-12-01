import { expect, test } from "@playwright/test";

const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL ?? "admin@sunviewhotel.com";
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD ?? "AdminStrongPassword!123";

test.describe("SunView Hospitality ERP E2E Journeys", () => {
  test("public Hotel Sun Plaza storefront renders and /dashboard redirects to /login", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(page.getByText("Hotel Sun Plaza").first()).toBeVisible();
    await expect(page.getByText("Direct Online Room Reservation")).toBeVisible();

    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login/);

    const homeLink = page.getByRole("link", { name: /Back to Public Website/i });
    await expect(homeLink).toBeVisible();
    await expect(homeLink).toHaveAttribute("href", "/");

    await page.getByLabel("Staff Email").fill(ADMIN_EMAIL);
    await page.getByLabel("Password").fill(ADMIN_PASSWORD);
    await page.getByRole("button", { name: "Sign In" }).click();

    await expect(page).toHaveURL(/\/dashboard/);
    await expect(page.getByText("Executive Operations Overview")).toBeVisible();
  });

  test("navigates across PMS, POS, KDS, Inventory, Finance & RBAC screens", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("Staff Email").fill(ADMIN_EMAIL);
    await page.getByLabel("Password").fill(ADMIN_PASSWORD);
    await page.getByRole("button", { name: "Sign In" }).click();
    await expect(page).toHaveURL(/\/dashboard/);

    const routes = [
      "/hotel/rooms",
      "/hotel/reservations",
      "/hotel/front-desk",
      "/housekeeping",
      "/restaurant/floor-map",
      "/pos",
      "/kds",
      "/inventory",
      "/inventory/purchases",
      "/finance/invoices",
      "/finance/payments",
      "/finance/reports",
      "/staff",
      "/settings",
    ];

    for (const route of routes) {
      await page.goto(route);
      await expect(page).toHaveURL(new RegExp(route.replace(/\//g, "\\/")));
    }
  });
});
