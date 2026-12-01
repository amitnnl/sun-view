import { formatCurrency, formatDateTime } from "@/lib/formatters";
import type { GuestFolio, Invoice, KitchenTicket, Order, Property } from "@/types/erp";

const DEFAULT_PROPERTY_HEADER = {
  legal_entity_name: "Hotel Sun Plaza Narnaul",
  name: "Hotel Sun Plaza",
  address_line1: "On Delhi State Highway No. 26, Sun Plaza Mall, 2nd Floor, Mahavir Chowk",
  city: "Narnaul",
  state: "Haryana",
  postal_code: "123001",
  phone: "+91 94682 94700",
  email: "hotelsunplazannl@gmail.com",
  gstin: "UNREGISTERED",
  state_code: "06",
};

/** Escape dynamic strings before inserting into printable HTML documents. */
export function escapeHtml(value: string | number | null | undefined): string {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function resolveProp(property?: Property | null) {
  if (!property) return DEFAULT_PROPERTY_HEADER;
  return {
    legal_entity_name: property.legal_entity_name || property.name || DEFAULT_PROPERTY_HEADER.legal_entity_name,
    name: property.name || DEFAULT_PROPERTY_HEADER.name,
    address_line1: property.address_line1 || DEFAULT_PROPERTY_HEADER.address_line1,
    city: property.city || DEFAULT_PROPERTY_HEADER.city,
    state: property.state || DEFAULT_PROPERTY_HEADER.state,
    postal_code: property.postal_code || DEFAULT_PROPERTY_HEADER.postal_code,
    phone: property.phone || DEFAULT_PROPERTY_HEADER.phone,
    email: property.email || DEFAULT_PROPERTY_HEADER.email,
    gstin: property.gstin || "UNREGISTERED",
    state_code: property.state_code || DEFAULT_PROPERTY_HEADER.state_code,
  };
}

/**
 * Print an HTML document cleanly via a hidden same-origin iframe so the ERP
 * layout stays untouched and per-template @page sizes (80mm thermal vs A4) apply.
 */
export function printHtmlDocument(html: string): void {
  if (typeof document === "undefined") return;
  const iframe = document.createElement("iframe");
  iframe.style.position = "fixed";
  iframe.style.right = "0";
  iframe.style.bottom = "0";
  iframe.style.width = "0";
  iframe.style.height = "0";
  iframe.style.border = "0";
  iframe.setAttribute("aria-hidden", "true");

  const cleanup = () => {
    setTimeout(() => {
      iframe.remove();
    }, 500);
  };

  iframe.onload = () => {
    const win = iframe.contentWindow;
    if (!win) {
      cleanup();
      return;
    }
    win.addEventListener("afterprint", cleanup, { once: true });
    win.focus();
    win.print();
    setTimeout(cleanup, 60_000);
  };

  iframe.srcdoc = html;
  document.body.appendChild(iframe);
}

function wrapThermalHtml(title: string, body: string): string {
  return `<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(title)}</title>
  <style>
    @page { size: 80mm auto; margin: 3mm; }
    * { box-sizing: border-box; }
    body {
      width: 74mm;
      margin: 0 auto;
      font-family: "Courier New", Consolas, monospace;
      font-size: 11px;
      line-height: 1.35;
      color: #000;
    }
    .center { text-align: center; }
    .right { text-align: right; }
    .bold { font-weight: 700; }
    .title { font-size: 14px; font-weight: 700; letter-spacing: 0.3px; }
    .muted { font-size: 10px; }
    .hr { border-top: 1px dashed #000; margin: 6px 0; }
    .row { display: flex; justify-content: space-between; gap: 6px; }
    table { width: 100%; border-collapse: collapse; margin: 4px 0; }
    th, td { padding: 2px 0; text-align: left; vertical-align: top; font-size: 10.5px; }
    th.num, td.num { text-align: right; white-space: nowrap; }
    .grand { font-size: 13px; font-weight: 700; }
    @media print { body { width: auto; } }
  </style>
</head>
<body>${body}</body>
</html>`;
}

function wrapA4Html(title: string, body: string): string {
  return `<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(title)}</title>
  <style>
    @page { size: A4; margin: 12mm; }
    * { box-sizing: border-box; }
    body {
      font-family: Arial, Helvetica, sans-serif;
      font-size: 12px;
      line-height: 1.45;
      color: #111827;
      margin: 0;
    }
    .header { border-bottom: 2px solid #0f172a; padding-bottom: 10px; margin-bottom: 14px; }
    .header h1 { margin: 0 0 4px 0; font-size: 20px; color: #0f172a; }
    .header p { margin: 2px 0; font-size: 11px; color: #334155; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 14px; }
    .box { border: 1px solid #cbd5e1; border-radius: 4px; padding: 8px 10px; font-size: 11.5px; }
    .box h3 { margin: 0 0 6px 0; font-size: 12px; text-transform: uppercase; color: #475569; }
    table { width: 100%; border-collapse: collapse; margin-bottom: 14px; }
    th, td { border: 1px solid #cbd5e1; padding: 6px 8px; font-size: 11.5px; text-align: left; }
    th { background: #0f172a; color: #fff; font-weight: 600; }
    .num { text-align: right; white-space: nowrap; }
    .summary { width: 280px; margin-left: auto; }
    .summary td { border: 1px solid #cbd5e1; padding: 5px 8px; }
    .summary tr.total td { background: #f1f5f9; font-weight: 700; font-size: 13px; }
    .footer { margin-top: 28px; display: flex; justify-content: space-between; font-size: 11px; color: #475569; }
  </style>
</head>
<body>${body}</body>
</html>`;
}

export function buildThermalOrderReceiptHtml(order: Order, property?: Property | null): string {
  const prop = resolveProp(property);
  const itemRows = order.items
    .map(
      (item) => `
      <tr>
        <td>${escapeHtml(item.item_name_snapshot)}${
          item.variant_name_snapshot ? ` (${escapeHtml(item.variant_name_snapshot)})` : ""
        }</td>
        <td class="num">${escapeHtml(item.quantity)}</td>
        <td class="num">${escapeHtml(formatCurrency(item.line_total))}</td>
      </tr>`,
    )
    .join("");

  const body = `
    <div class="center">
      <div class="title">${escapeHtml(prop.name)}</div>
      <div class="muted">${escapeHtml(prop.address_line1)}, ${escapeHtml(prop.city)} - ${escapeHtml(prop.postal_code)}</div>
      <div class="muted">Ph: ${escapeHtml(prop.phone)} | GSTIN: ${escapeHtml(prop.gstin)}</div>
    </div>
    <div class="hr"></div>
    <div class="center bold">RESTAURANT BILL / GUEST CHECK</div>
    <div class="row"><span>Order:</span><span class="bold">${escapeHtml(order.order_number)}</span></div>
    <div class="row"><span>Type:</span><span>${escapeHtml(order.order_type)}${order.table_id ? ` • Table #${order.table_id}` : ""}</span></div>
    <div class="row"><span>Date:</span><span>${escapeHtml(formatDateTime(order.created_at))}</span></div>
    ${order.customer_name ? `<div class="row"><span>Guest:</span><span>${escapeHtml(order.customer_name)}</span></div>` : ""}
    <div class="hr"></div>
    <table>
      <thead>
        <tr><th>Item</th><th class="num">Qty</th><th class="num">Amount</th></tr>
      </thead>
      <tbody>${itemRows}</tbody>
    </table>
    <div class="hr"></div>
    <div class="row"><span>Subtotal</span><span>${escapeHtml(formatCurrency(order.subtotal))}</span></div>
    ${Number(order.discount_amount) > 0 ? `<div class="row"><span>Discount</span><span>-${escapeHtml(formatCurrency(order.discount_amount))}</span></div>` : ""}
    ${Number(order.service_charge_amount) > 0 ? `<div class="row"><span>Service Charge</span><span>${escapeHtml(formatCurrency(order.service_charge_amount))}</span></div>` : ""}
    <div class="row"><span>GST / Taxes</span><span>${escapeHtml(formatCurrency(order.tax_amount))}</span></div>
    ${Number(order.round_off) !== 0 ? `<div class="row"><span>Round Off</span><span>${escapeHtml(order.round_off)}</span></div>` : ""}
    <div class="hr"></div>
    <div class="row grand"><span>GRAND TOTAL</span><span>${escapeHtml(formatCurrency(order.grand_total))}</span></div>
    <div class="hr"></div>
    <div class="center muted">Thank you for visiting ${escapeHtml(prop.name)}!</div>
  `;
  return wrapThermalHtml(`Receipt ${order.order_number}`, body);
}

export function buildThermalKotSlipHtml(ticket: KitchenTicket, property?: Property | null): string {
  const prop = resolveProp(property);
  const itemsHtml = ticket.items
    .map(
      (item) => `
      <div style="margin-bottom:5px;">
        <div class="bold">${escapeHtml(item.quantity)} x ${escapeHtml(item.item_name)}</div>
        ${item.variant_name ? `<div class="muted">Variant: ${escapeHtml(item.variant_name)}</div>` : ""}
        ${item.modifiers.length ? `<div class="muted">+ ${escapeHtml(item.modifiers.join(", "))}</div>` : ""}
        ${item.prep_notes ? `<div class="bold">NOTE: ${escapeHtml(item.prep_notes)}</div>` : ""}
      </div>`,
    )
    .join("");

  const body = `
    <div class="center bold">${escapeHtml(prop.name)} — KITCHEN KOT</div>
    <div class="hr"></div>
    <div class="row"><span class="bold">KOT:</span><span class="bold">${escapeHtml(ticket.ticket_number)}</span></div>
    <div class="row"><span>Table / Order:</span><span class="bold">${escapeHtml(ticket.table_label ?? `Order #${ticket.order_id}`)}</span></div>
    <div class="row"><span>Priority:</span><span>${escapeHtml(ticket.priority)} (${escapeHtml(ticket.status)})</span></div>
    <div class="row"><span>Fired At:</span><span>${escapeHtml(formatDateTime(ticket.created_at, "dd MMM hh:mm a"))}</span></div>
    <div class="hr"></div>
    ${itemsHtml}
    <div class="hr"></div>
    <div class="center muted">*** KITCHEN COPY (NO PRICES) ***</div>
  `;
  return wrapThermalHtml(`KOT ${ticket.ticket_number}`, body);
}

export function buildInvoicePrintHtml(
  invoice: Invoice,
  format: "thermal" | "a4",
  property?: Property | null,
): string {
  const prop = resolveProp(property);

  if (format === "thermal") {
    const itemRows = invoice.items
      .map(
        (it) => `
        <tr>
          <td>${escapeHtml(it.description)}<br/><span class="muted">SAC ${escapeHtml(it.sac_hsn_code)}</span></td>
          <td class="num">${escapeHtml(it.quantity)}</td>
          <td class="num">${escapeHtml(formatCurrency(it.line_total))}</td>
        </tr>`,
      )
      .join("");

    const taxRows = invoice.is_interstate
      ? `<div class="row"><span>IGST</span><span>${escapeHtml(formatCurrency(invoice.igst_total))}</span></div>`
      : `<div class="row"><span>CGST</span><span>${escapeHtml(formatCurrency(invoice.cgst_total))}</span></div>
         <div class="row"><span>SGST</span><span>${escapeHtml(formatCurrency(invoice.sgst_total))}</span></div>`;

    const body = `
      <div class="center">
        <div class="title">${escapeHtml(prop.name)}</div>
        <div class="muted">${escapeHtml(prop.legal_entity_name)}</div>
        <div class="muted">${escapeHtml(prop.address_line1)}, ${escapeHtml(prop.city)} - ${escapeHtml(prop.postal_code)}</div>
        <div class="muted">GSTIN: ${escapeHtml(prop.gstin)} | State: ${escapeHtml(prop.state_code)}</div>
      </div>
      <div class="hr"></div>
      <div class="center bold">TAX INVOICE</div>
      <div class="row"><span>Invoice No:</span><span class="bold">${escapeHtml(invoice.invoice_number)}</span></div>
      <div class="row"><span>Date:</span><span>${escapeHtml(formatDateTime(invoice.issued_at))}</span></div>
      <div class="row"><span>Customer:</span><span>${escapeHtml(invoice.customer_name)}</span></div>
      ${invoice.customer_gstin ? `<div class="row"><span>Buyer GSTIN:</span><span>${escapeHtml(invoice.customer_gstin)}</span></div>` : ""}
      <div class="row"><span>Place of Supply:</span><span>${escapeHtml(invoice.place_of_supply_state_code)}</span></div>
      <div class="hr"></div>
      <table>
        <thead><tr><th>Item</th><th class="num">Qty</th><th class="num">Total</th></tr></thead>
        <tbody>${itemRows}</tbody>
      </table>
      <div class="hr"></div>
      <div class="row"><span>Taxable Value</span><span>${escapeHtml(formatCurrency(invoice.taxable_amount))}</span></div>
      ${Number(invoice.discount_amount) > 0 ? `<div class="row"><span>Discount</span><span>-${escapeHtml(formatCurrency(invoice.discount_amount))}</span></div>` : ""}
      ${taxRows}
      <div class="hr"></div>
      <div class="row grand"><span>GRAND TOTAL</span><span>${escapeHtml(formatCurrency(invoice.grand_total))}</span></div>
      <div class="row"><span>Paid</span><span>${escapeHtml(formatCurrency(invoice.paid_amount))}</span></div>
      <div class="row"><span>Balance Due</span><span>${escapeHtml(formatCurrency(invoice.balance_due))}</span></div>
      <div class="hr"></div>
      <div class="center muted">Status: ${escapeHtml(invoice.status)} (${escapeHtml(invoice.payment_status)})</div>
      <div class="center muted">Thank you for staying / dining with us!</div>
    `;
    return wrapThermalHtml(`Tax Invoice ${invoice.invoice_number}`, body);
  }

  const itemRows = invoice.items
    .map(
      (it) => `
      <tr>
        <td>${escapeHtml(it.description)}</td>
        <td>${escapeHtml(it.sac_hsn_code)}</td>
        <td class="num">${escapeHtml(it.quantity)}</td>
        <td class="num">${escapeHtml(formatCurrency(it.unit_price))}</td>
        <td class="num">${escapeHtml(formatCurrency(it.taxable_amount))}</td>
        <td class="num">${escapeHtml(formatCurrency(it.cgst_amount))}</td>
        <td class="num">${escapeHtml(formatCurrency(invoice.is_interstate ? it.igst_amount : it.sgst_amount))}</td>
        <td class="num">${escapeHtml(formatCurrency(it.line_total))}</td>
      </tr>`,
    )
    .join("");

  const body = `
    <div class="header">
      <h1>${escapeHtml(prop.legal_entity_name)} (${escapeHtml(prop.name)})</h1>
      <p>${escapeHtml(prop.address_line1)}, ${escapeHtml(prop.city)}, ${escapeHtml(prop.state)} - ${escapeHtml(prop.postal_code)}</p>
      <p>Phone: ${escapeHtml(prop.phone)} | Email: ${escapeHtml(prop.email)} | GSTIN: <strong>${escapeHtml(prop.gstin)}</strong> | State Code: ${escapeHtml(prop.state_code)}</p>
    </div>
    <div class="grid">
      <div class="box">
        <h3>Tax Invoice Details</h3>
        <div><strong>Invoice No:</strong> ${escapeHtml(invoice.invoice_number)}</div>
        <div><strong>Issued At:</strong> ${escapeHtml(formatDateTime(invoice.issued_at))}</div>
        <div><strong>Type:</strong> ${escapeHtml(invoice.invoice_type)}</div>
        <div><strong>Status:</strong> ${escapeHtml(invoice.status)} / ${escapeHtml(invoice.payment_status)}</div>
      </div>
      <div class="box">
        <h3>Billed To</h3>
        <div><strong>Name:</strong> ${escapeHtml(invoice.customer_name)}</div>
        <div><strong>Customer GSTIN:</strong> ${escapeHtml(invoice.customer_gstin || "N/A")}</div>
        <div><strong>Place of Supply:</strong> State Code ${escapeHtml(invoice.place_of_supply_state_code)} (${invoice.is_interstate ? "Interstate IGST" : "Intra-State CGST+SGST"})</div>
      </div>
    </div>
    <table>
      <thead>
        <tr>
          <th>Description</th>
          <th>SAC/HSN</th>
          <th class="num">Qty</th>
          <th class="num">Rate</th>
          <th class="num">Taxable</th>
          <th class="num">CGST</th>
          <th class="num">${invoice.is_interstate ? "IGST" : "SGST"}</th>
          <th class="num">Total</th>
        </tr>
      </thead>
      <tbody>${itemRows}</tbody>
    </table>
    <table class="summary">
      <tr><td>Taxable Amount</td><td class="num">${escapeHtml(formatCurrency(invoice.taxable_amount))}</td></tr>
      <tr><td>Discount</td><td class="num">${escapeHtml(formatCurrency(invoice.discount_amount))}</td></tr>
      <tr><td>Service Charge</td><td class="num">${escapeHtml(formatCurrency(invoice.service_charge_amount))}</td></tr>
      <tr><td>CGST</td><td class="num">${escapeHtml(formatCurrency(invoice.cgst_total))}</td></tr>
      <tr><td>SGST</td><td class="num">${escapeHtml(formatCurrency(invoice.sgst_total))}</td></tr>
      <tr><td>IGST</td><td class="num">${escapeHtml(formatCurrency(invoice.igst_total))}</td></tr>
      <tr class="total"><td>Grand Total</td><td class="num">${escapeHtml(formatCurrency(invoice.grand_total))}</td></tr>
      <tr><td>Paid Amount</td><td class="num">${escapeHtml(formatCurrency(invoice.paid_amount))}</td></tr>
      <tr><td>Balance Due</td><td class="num">${escapeHtml(formatCurrency(invoice.balance_due))}</td></tr>
    </table>
    <div class="footer">
      <span>Computer-generated GST Tax Invoice</span>
      <span>Authorized Signatory (${escapeHtml(prop.name)})</span>
    </div>
  `;
  return wrapA4Html(`Tax Invoice ${invoice.invoice_number}`, body);
}

export function buildGuestFolioPrintHtml(folio: GuestFolio, property?: Property | null): string {
  const prop = resolveProp(property);
  const txRows = folio.transactions
    .map(
      (tx) => `
      <tr>
        <td>${escapeHtml(formatDateTime(tx.posted_at))}</td>
        <td>${escapeHtml(tx.transaction_type)}</td>
        <td>${escapeHtml(tx.description)}</td>
        <td class="num">${escapeHtml(formatCurrency(tx.base_amount))}</td>
        <td class="num">${escapeHtml(formatCurrency(tx.tax_amount))}</td>
        <td class="num">${escapeHtml(formatCurrency(tx.net_amount))}</td>
      </tr>`,
    )
    .join("");

  const body = `
    <div class="header">
      <h1>${escapeHtml(prop.legal_entity_name)} — Guest Folio Statement</h1>
      <p>${escapeHtml(prop.address_line1)}, ${escapeHtml(prop.city)}, ${escapeHtml(prop.state)} - ${escapeHtml(prop.postal_code)}</p>
      <p>Phone: ${escapeHtml(prop.phone)} | GSTIN: <strong>${escapeHtml(prop.gstin)}</strong></p>
    </div>
    <div class="grid">
      <div class="box">
        <h3>Folio Reference</h3>
        <div><strong>Folio No:</strong> ${escapeHtml(folio.folio_number)}</div>
        <div><strong>Reservation ID:</strong> #${escapeHtml(folio.reservation_id)}</div>
        <div><strong>Status:</strong> ${escapeHtml(folio.status)}</div>
      </div>
      <div class="box">
        <h3>Stay Timeline</h3>
        <div><strong>Opened At:</strong> ${escapeHtml(formatDateTime(folio.opened_at))}</div>
        <div><strong>Closed At:</strong> ${folio.closed_at ? escapeHtml(formatDateTime(folio.closed_at)) : "Active Stay"}</div>
      </div>
    </div>
    <table>
      <thead>
        <tr>
          <th>Posted At</th>
          <th>Type</th>
          <th>Description</th>
          <th class="num">Base</th>
          <th class="num">Tax</th>
          <th class="num">Net</th>
        </tr>
      </thead>
      <tbody>${txRows}</tbody>
    </table>
    <table class="summary">
      <tr><td>Total Charges</td><td class="num">${escapeHtml(formatCurrency(folio.total_charges))}</td></tr>
      <tr><td>Total Taxes</td><td class="num">${escapeHtml(formatCurrency(folio.total_taxes))}</td></tr>
      <tr><td>Total Discounts</td><td class="num">${escapeHtml(formatCurrency(folio.total_discounts))}</td></tr>
      <tr><td>Total Payments</td><td class="num">${escapeHtml(formatCurrency(folio.total_payments))}</td></tr>
      <tr class="total"><td>Balance Due</td><td class="num">${escapeHtml(formatCurrency(folio.balance_due))}</td></tr>
    </table>
    <div class="footer">
      <span>Guest Signature: ________________________</span>
      <span>Front Desk / Cashier (${escapeHtml(prop.name)})</span>
    </div>
  `;
  return wrapA4Html(`Guest Folio ${folio.folio_number}`, body);
}

export function printThermalOrderReceipt(order: Order, property?: Property | null): void {
  printHtmlDocument(buildThermalOrderReceiptHtml(order, property));
}

export function printThermalKotSlip(ticket: KitchenTicket, property?: Property | null): void {
  printHtmlDocument(buildThermalKotSlipHtml(ticket, property));
}

export function printGstInvoiceDocument(
  invoice: Invoice,
  format: "thermal" | "a4",
  property?: Property | null,
): void {
  printHtmlDocument(buildInvoicePrintHtml(invoice, format, property));
}

export function printGuestFolioStatement(folio: GuestFolio, property?: Property | null): void {
  printHtmlDocument(buildGuestFolioPrintHtml(folio, property));
}
