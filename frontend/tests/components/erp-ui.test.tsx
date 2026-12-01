import { describe, expect, it } from "vitest";
import { formatCurrency, formatQuantity, toNumeric } from "@/lib/formatters";
import { getStatusBadgeTone, hasAnyPermission, hasPermission } from "@/lib/permissions";
import {
  buildInvoicePrintHtml,
  buildThermalKotSlipHtml,
  escapeHtml,
} from "@/lib/print-templates";
import { useAuthStore } from "@/stores/auth-store";
import type { AuthMe, Invoice, KitchenTicket } from "@/types/erp";

const sampleUser: AuthMe = {
  id: 2,
  organization_id: 1,
  default_property_id: 1,
  default_branch_id: 1,
  employee_code: "EMP-02",
  full_name: "Priya Reception",
  email: "priya@sunviewhotel.com",
  phone: "9876500001",
  is_active: true,
  is_super_admin: false,
  last_login_at: null,
  roles: ["front_desk"],
  permissions: ["rooms:view", "reservations:view", "reservations:create", "front_desk:create"],
};

describe("ERP Formatting & Precision Utilities", () => {
  it("parses decimal strings safely and rejects NaN", () => {
    expect(toNumeric("4200.50")).toBe(4200.5);
    expect(toNumeric("")).toBe(0);
    expect(toNumeric(null)).toBe(0);
    expect(toNumeric("not-a-number")).toBe(0);
  });

  it("formats INR currency and 3-decimal stock quantities accurately", () => {
    expect(formatCurrency("1234.50")).toContain("1,234.50");
    expect(formatQuantity("12.5")).toBe("12.500");
  });
});

describe("RBAC UI Permission Guards & Status Badges", () => {
  it("enforces fine-grained permission checks", () => {
    expect(hasPermission(sampleUser, "reservations:create")).toBe(true);
    expect(hasPermission(sampleUser, "invoices:cancel")).toBe(false);
    expect(hasAnyPermission(sampleUser, ["invoices:cancel", "front_desk:create"])).toBe(true);
    expect(hasPermission(null, "rooms:view")).toBe(false);
  });

  it("grants full permissions for super admin", () => {
    expect(hasPermission({ ...sampleUser, is_super_admin: true }, "roles:delete")).toBe(true);
  });

  it("maps operational status badges consistently", () => {
    expect(getStatusBadgeTone("AVAILABLE")).toContain("emerald");
    expect(getStatusBadgeTone("DIRTY")).toContain("amber");
    expect(getStatusBadgeTone("CANCELLED")).toContain("rose");
  });
});

describe("Auth & Property Context Store", () => {
  it("stores and clears authenticated session cleanly", () => {
    const store = useAuthStore.getState();
    store.setSession({
      accessToken: "jwt-token-xyz",
      refreshToken: "ref-token-abc",
      user: sampleUser,
    });

    const afterLogin = useAuthStore.getState();
    expect(afterLogin.accessToken).toBe("jwt-token-xyz");
    expect(afterLogin.user?.email).toBe("priya@sunviewhotel.com");
    expect(afterLogin.activePropertyId).toBe(1);

    afterLogin.setPropertyContext(3, 5);
    expect(useAuthStore.getState().activePropertyId).toBe(3);
    expect(useAuthStore.getState().activeBranchId).toBe(5);

    useAuthStore.getState().clearSession();
    expect(useAuthStore.getState().accessToken).toBeNull();
    expect(useAuthStore.getState().user).toBeNull();
  });
});

describe("Thermal & A4 Print Template Generators", () => {
  it("escapes HTML safely and formats 80mm KOT & A4 GST invoices", () => {
    expect(escapeHtml('<script>alert("x")</script>')).toBe(
      "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;",
    );

    const ticket: KitchenTicket = {
      id: 1,
      outlet_id: 1,
      order_id: 10,
      kitchen_station_id: 1,
      ticket_number: "KOT-000010",
      status: "NEW",
      priority: "HIGH",
      table_label: "Table T1",
      accepted_at: null,
      preparing_at: null,
      ready_at: null,
      served_at: null,
      created_at: "2026-12-01T10:00:00Z",
      items: [
        {
          id: 1,
          order_item_id: 1,
          item_name: "Paneer Tikka <Special>",
          variant_name: "Full",
          modifiers: ["Extra Mint Chutney"],
          quantity: "2",
          status: "NEW",
          prep_notes: "Less spicy",
          ready_at: null,
        },
      ],
    };

    const kotHtml = buildThermalKotSlipHtml(ticket);
    expect(kotHtml).toContain("KOT-000010");
    expect(kotHtml).toContain("Paneer Tikka &lt;Special&gt;");
    expect(kotHtml).toContain("80mm auto");

    const inv: Invoice = {
      id: 5,
      property_id: 1,
      branch_id: 1,
      invoice_number: "INV-000005",
      invoice_type: "RESTAURANT_POS",
      guest_folio_id: null,
      order_id: 10,
      guest_id: null,
      status: "ISSUED",
      payment_status: "UNPAID",
      place_of_supply_state_code: "06",
      is_interstate: false,
      customer_name: "Rajesh Sharma",
      customer_gstin: null,
      discount_amount: "0.00",
      service_charge_amount: "0.00",
      taxable_amount: "500.00",
      cgst_total: "12.50",
      sgst_total: "12.50",
      igst_total: "0.00",
      cess_total: "0.00",
      round_off: "0.00",
      grand_total: "525.00",
      paid_amount: "0.00",
      balance_due: "525.00",
      issued_at: "2026-12-01T10:05:00Z",
      items: [
        {
          id: 1,
          description: "Paneer Tikka",
          sac_hsn_code: "996331",
          quantity: "2.000",
          unit_price: "250.00",
          discount_amount: "0.00",
          taxable_amount: "500.00",
          cgst_rate: "2.50",
          cgst_amount: "12.50",
          sgst_rate: "2.50",
          sgst_amount: "12.50",
          igst_rate: "0.00",
          igst_amount: "0.00",
          cess_amount: "0.00",
          line_total: "525.00",
        },
      ],
    };

    const a4Html = buildInvoicePrintHtml(inv, "a4");
    expect(a4Html).toContain("INV-000005");
    expect(a4Html).toContain("Hotel Sun Plaza Narnaul");
    expect(a4Html).toContain("CGST");
  });
});
