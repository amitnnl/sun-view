export interface ApiMeta {
  page?: number;
  page_size?: number;
  total?: number;
}

export interface ApiSuccessResponse<T> {
  success: boolean;
  data: T;
  meta?: ApiMeta;
}

export interface ApiErrorEnvelope {
  success: false;
  error: {
    code: string;
    message: string;
    details?: unknown;
    request_id?: string;
  };
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_seconds: number;
}

export interface AuthMe {
  id: number;
  organization_id: number;
  default_property_id: number | null;
  default_branch_id: number | null;
  employee_code: string | null;
  full_name: string;
  email: string;
  phone: string | null;
  is_active: boolean;
  is_super_admin: boolean;
  last_login_at: string | null;
  roles: string[];
  permissions: string[];
}

export interface Property {
  id: number;
  organization_id: number;
  code: string;
  name: string;
  legal_entity_name: string;
  gstin: string | null;
  state_code: string;
  address_line1: string;
  city: string;
  state: string;
  country: string;
  postal_code: string;
  phone: string;
  email: string;
  timezone: string;
  checkin_time: string;
  checkout_time: string;
  is_active: boolean;
}

export interface Branch {
  id: number;
  property_id: number;
  code: string;
  name: string;
  is_main_branch: boolean;
  is_active: boolean;
}

export interface NotificationItem {
  id: number;
  property_id: number | null;
  event_type: string;
  title: string;
  body: string;
  status: string;
  read_at: string | null;
}

export interface SystemSetting {
  id: number;
  property_id: number | null;
  outlet_id: number | null;
  setting_key: string;
  setting_value: Record<string, unknown>;
}

export interface GlobalSearchHit {
  kind: string;
  id: number;
  title: string;
  subtitle: string;
  href: string;
}

// --- Hotel PMS & Housekeeping ---
export interface Amenity {
  id: number;
  organization_id: number;
  name: string;
  icon: string | null;
  category: string | null;
}

export interface RoomType {
  id: number;
  property_id: number;
  code: string;
  name: string;
  category: string;
  base_occupancy_adults: number;
  max_occupancy_adults: number;
  max_occupancy_children: number;
  max_total_occupancy: number;
  bed_configuration: string;
  base_price: string;
  extra_adult_charge: string;
  extra_child_charge: string;
  tax_category_id: number;
  description: string | null;
  is_active: boolean;
}

export interface Room {
  id: number;
  property_id: number;
  branch_id: number;
  room_type_id: number;
  room_number: string;
  floor: string;
  wing: string | null;
  bed_configuration: string | null;
  status: string;
  housekeeping_status: string;
  base_price_override: string | null;
  effective_base_price: string | null;
  room_type_name: string | null;
  category: string | null;
  amenities: string[];
  is_active: boolean;
}

export interface RatePlan {
  id: number;
  property_id: number;
  room_type_id: number;
  code: string;
  name: string;
  meal_plan: string;
  base_nightly_rate: string;
  is_tax_inclusive: boolean;
  early_checkin_hourly_fee: string;
  late_checkout_hourly_fee: string;
  is_corporate: boolean;
  is_active: boolean;
}

export interface AvailableRoomQuote {
  room_id: number;
  room_number: string;
  floor: string;
  room_type_id: number;
  room_type_name: string;
  category: string;
  max_total_occupancy: number;
  nightly_breakdown: Record<string, string>;
  subtotal: string;
  tax_amount: string;
  total_estimate: string;
}

export interface Guest {
  id: number;
  organization_id: number;
  guest_code: string;
  full_name: string;
  mobile_number: string;
  email: string | null;
  city: string | null;
  state: string | null;
  country: string | null;
  nationality: string | null;
  gstin: string | null;
  company_name: string | null;
  is_vip: boolean;
  is_blacklisted: boolean;
}

export interface GuestDocument {
  id: number;
  guest_id: number;
  id_proof_type: string;
  id_proof_masked: string;
  id_proof_number_plain: string | null;
  issuing_country: string | null;
  expiry_date: string | null;
  verified_at: string | null;
}

export interface Reservation {
  id: number;
  property_id: number;
  branch_id: number;
  booking_ref: string;
  primary_guest_id: number;
  booking_type: string;
  booking_source: string;
  status: string;
  check_in_date: string;
  check_out_date: string;
  total_adults: number;
  total_children: number;
  estimated_subtotal: string;
  discount_amount: string;
  estimated_tax: string;
  estimated_total: string;
  advance_paid: string;
  special_requests: string | null;
  rooms: Array<{
    id: number;
    room_type_id: number;
    room_id: number | null;
    rate_plan_id: number;
    check_in_date: string;
    check_out_date: string;
    adults: number;
    children: number;
    nightly_rate: string;
    extra_person_charge: string;
    status: string;
  }>;
  created_at: string;
}

export interface FolioTransaction {
  id: number;
  transaction_type: string;
  source_type: string;
  source_id: number;
  description: string;
  base_amount: string;
  tax_amount: string;
  net_amount: string;
  posted_at: string;
}

export interface GuestFolio {
  id: number;
  property_id: number;
  reservation_id: number;
  guest_id: number;
  folio_number: string;
  status: string;
  total_charges: string;
  total_taxes: string;
  total_discounts: string;
  total_payments: string;
  balance_due: string;
  opened_at: string;
  closed_at: string | null;
  transactions: FolioTransaction[];
}

export interface HousekeepingTask {
  id: number;
  property_id: number;
  room_id: number;
  task_type: string;
  priority: string;
  status: string;
  assigned_to: number | null;
  notes: string | null;
  created_at: string;
}

export interface MaintenanceRequest {
  id: number;
  property_id: number;
  room_id: number | null;
  location_label: string | null;
  title: string;
  description: string;
  priority: string;
  status: string;
  blocks_room_sale: boolean;
  resolution_notes: string | null;
  created_at: string;
}

// --- Restaurant, POS & KDS ---
export interface Outlet {
  id: number;
  property_id: number;
  branch_id: number;
  code: string;
  name: string;
  outlet_type: string;
  service_charge_percent: string;
  default_tax_category_id: number | null;
  is_active: boolean;
}

export interface DiningArea {
  id: number;
  outlet_id: number;
  name: string;
  sort_order: number;
}

export interface KitchenStation {
  id: number;
  outlet_id: number;
  code: string;
  name: string;
}

export interface DiningTable {
  id: number;
  outlet_id: number;
  area_id: number;
  table_number: string;
  seating_capacity: number;
  status: string;
  pos_x: number;
  pos_y: number;
  shape: string;
}

export interface TableReservation {
  id: number;
  outlet_id: number;
  table_id: number | null;
  reservation_code: string;
  customer_name: string;
  customer_phone: string;
  party_size: number;
  reservation_date: string;
  start_time: string;
  end_time: string;
  status: string;
  special_requests: string | null;
}

export interface WaitlistEntry {
  id: number;
  outlet_id: number;
  customer_name: string;
  customer_phone: string;
  party_size: number;
  estimated_wait_minutes: number | null;
  status: string;
  table_id: number | null;
  joined_at: string;
}

export interface MenuCategory {
  id: number;
  outlet_id: number;
  parent_id: number | null;
  name: string;
  description: string | null;
  sort_order: number;
  is_active: boolean;
}

export interface MenuItem {
  id: number;
  outlet_id: number;
  category_id: number;
  kitchen_station_id: number;
  sku: string;
  name: string;
  description: string | null;
  selling_price: string;
  cost_price: string;
  tax_category_id: number;
  is_tax_inclusive: boolean;
  dietary_type: string;
  prep_time_minutes: number;
  is_available: boolean;
  is_active: boolean;
  variants: Array<{
    id: number;
    name: string;
    selling_price: string;
    is_default: boolean;
    is_available: boolean;
  }>;
}

export interface OrderItem {
  id: number;
  menu_item_id: number;
  menu_variant_id: number | null;
  kitchen_station_id: number;
  item_name_snapshot: string;
  variant_name_snapshot: string | null;
  quantity: string;
  unit_price: string;
  modifiers_total: string;
  taxable_amount: string;
  cgst_amount: string;
  sgst_amount: string;
  igst_amount: string;
  cess_amount: string;
  line_total: string;
  special_instructions: string | null;
  kot_status: string;
}

export interface Order {
  id: number;
  property_id: number;
  outlet_id: number;
  order_number: string;
  order_type: string;
  status: string;
  table_id: number | null;
  reservation_id: number | null;
  room_id: number | null;
  guest_folio_id: number | null;
  guest_count: number;
  customer_name: string | null;
  customer_phone: string | null;
  subtotal: string;
  discount_amount: string;
  service_charge_amount: string;
  tax_amount: string;
  round_off: string;
  grand_total: string;
  items: OrderItem[];
  created_at: string;
}

// Financially Isolated KDS DTO (No prices, taxes, or totals)
export interface KitchenTicket {
  id: number;
  outlet_id: number;
  order_id: number;
  kitchen_station_id: number;
  ticket_number: string;
  status: string;
  priority: string;
  table_label: string | null;
  accepted_at: string | null;
  preparing_at: string | null;
  ready_at: string | null;
  served_at: string | null;
  created_at: string;
  items: Array<{
    id: number;
    order_item_id: number;
    item_name: string;
    variant_name: string | null;
    modifiers: string[];
    quantity: string;
    status: string;
    prep_notes: string | null;
    ready_at: string | null;
  }>;
}

// --- Finance, Billing & Reports ---
export interface TaxCategory {
  id: number;
  organization_id: number;
  code: string;
  name: string;
  sac_hsn_code: string;
  description: string | null;
  is_active: boolean;
  tax_rates: Array<{
    id: number;
    cgst_rate: string;
    sgst_rate: string;
    igst_rate: string;
    cess_rate: string;
    min_tariff_amount: string | null;
    max_tariff_amount: string | null;
  }>;
}

export interface DiscountRule {
  id: number;
  code: string | null;
  name: string;
  applies_to: string;
  discount_type: string;
  value: string;
  is_active: boolean;
}

export interface InvoiceItem {
  id: number;
  description: string;
  sac_hsn_code: string;
  quantity: string;
  unit_price: string;
  discount_amount: string;
  taxable_amount: string;
  cgst_rate: string;
  cgst_amount: string;
  sgst_rate: string;
  sgst_amount: string;
  igst_rate: string;
  igst_amount: string;
  cess_amount: string;
  line_total: string;
}

export interface Invoice {
  id: number;
  property_id: number;
  branch_id: number;
  invoice_number: string;
  invoice_type: string;
  guest_folio_id: number | null;
  order_id: number | null;
  guest_id: number | null;
  status: string;
  payment_status: string;
  place_of_supply_state_code: string;
  is_interstate: boolean;
  customer_name: string;
  customer_gstin: string | null;
  discount_amount: string;
  service_charge_amount: string;
  taxable_amount: string;
  cgst_total: string;
  sgst_total: string;
  igst_total: string;
  cess_total: string;
  round_off: string;
  grand_total: string;
  paid_amount: string;
  balance_due: string;
  issued_at: string;
  items: InvoiceItem[];
}

export interface PaymentRecord {
  id: number;
  property_id: number;
  payment_number: string;
  guest_folio_id: number | null;
  reservation_id: number | null;
  payment_method: string;
  amount: string;
  refunded_amount: string;
  currency: string;
  status: string;
  external_reference: string | null;
  card_last4: string | null;
  received_at: string;
}

export interface RefundRecord {
  id: number;
  payment_id: number;
  invoice_id: number | null;
  refund_number: string;
  refund_method: string;
  amount: string;
  reason: string;
  status: string;
  refunded_at: string;
}

export interface ExpenseRecord {
  id: number;
  property_id: number;
  branch_id: number;
  expense_number: string;
  category: string;
  vendor_name: string | null;
  amount: string;
  tax_amount: string;
  total_amount: string;
  expense_date: string;
  payment_method: string;
  reference_no: string | null;
  description: string | null;
}

export interface CashRegister {
  id: number;
  property_id: number;
  branch_id: number;
  outlet_id: number | null;
  register_name: string;
  opened_at: string;
  opening_balance: string;
  expected_closing_balance: string | null;
  actual_closing_balance: string | null;
  variance_amount: string | null;
  status: string;
}

export interface ExecutiveKpiReport {
  date_from: string;
  date_to: string;
  hotel: {
    total_rooms: number;
    available_rooms: number;
    occupied_rooms: number;
    reserved_rooms: number;
    out_of_service_rooms: number;
    occupancy_percentage: string;
    average_daily_rate: string;
    revpar: string;
    todays_checkins: number;
    todays_checkouts: number;
    upcoming_reservations: number;
  };
  restaurant: {
    todays_sales: string;
    total_orders: number;
    dine_in_sales: string;
    takeaway_sales: string;
    room_service_sales: string;
    average_order_value: string;
    active_tables: number;
    pending_kitchen_orders: number;
    best_selling_items: Array<{
      menu_item_id: number;
      item_name: string;
      quantity_sold: string;
      revenue: string;
    }>;
  };
  financial: {
    total_revenue: string;
    room_revenue: string;
    restaurant_revenue: string;
    other_revenue: string;
    tax_collected: string;
    total_expenses: string;
    outstanding_receivables: string;
    total_refunds: string;
    net_operating_performance: string;
    payment_mode_breakdown: Record<string, string>;
  };
}

// --- Inventory & Procurement ---
export interface InventoryCategory {
  id: number;
  organization_id: number;
  parent_id: number | null;
  name: string;
  category_type: string;
  is_active: boolean;
}

export interface InventoryItem {
  id: number;
  organization_id: number;
  category_id: number;
  sku: string;
  name: string;
  unit_of_measure: string;
  reorder_level: string;
  reorder_quantity: string;
  standard_cost: string;
  track_expiry: boolean;
  is_active: boolean;
}

export interface StockBalance {
  id: number;
  property_id: number;
  branch_id: number;
  inventory_item_id: number;
  quantity_on_hand: string;
  reserved_quantity: string;
  average_unit_cost: string;
  item_name: string | null;
  sku: string | null;
  unit_of_measure: string | null;
  reorder_level: string | null;
}

export interface StockMovement {
  id: number;
  property_id: number;
  branch_id: number;
  inventory_item_id: number;
  movement_type: string;
  reference_type: string;
  reference_id: number;
  quantity_change: string;
  balance_after: string;
  unit_cost: string;
  notes: string | null;
  created_at: string;
}

export interface InventoryAlerts {
  low_stock_items: StockBalance[];
  expiring_batches: Array<{
    id: number;
    branch_id: number;
    inventory_item_id: number;
    batch_number: string;
    expiry_date: string | null;
    remaining_quantity: string;
  }>;
}

export interface Recipe {
  id: number;
  outlet_id: number;
  menu_item_id: number;
  menu_variant_id: number | null;
  yield_quantity: string;
  instructions: string | null;
  is_active: boolean;
  items: Array<{
    id: number;
    inventory_item_id: number;
    quantity: string;
    wastage_factor_percent: string;
  }>;
}

export interface Supplier {
  id: number;
  organization_id: number;
  code: string;
  name: string;
  contact_person: string | null;
  phone: string;
  email: string | null;
  gstin: string | null;
  payment_terms_days: number;
  is_active: boolean;
}

export interface PurchaseOrder {
  id: number;
  property_id: number;
  branch_id: number;
  supplier_id: number;
  po_number: string;
  status: string;
  order_date: string;
  expected_delivery_date: string | null;
  subtotal: string;
  tax_amount: string;
  grand_total: string;
  items: Array<{
    id: number;
    inventory_item_id: number;
    ordered_quantity: string;
    received_quantity: string;
    unit_price: string;
    tax_rate: string;
    line_total: string;
  }>;
}

// --- Users, Roles, Permissions & Audit Logs ---
export interface StaffUser {
  id: number;
  organization_id: number;
  default_property_id: number | null;
  default_branch_id: number | null;
  employee_code: string | null;
  full_name: string;
  email: string;
  phone: string | null;
  is_active: boolean;
  is_super_admin: boolean;
  failed_login_attempts: number;
  last_login_at: string | null;
  roles: string[];
  created_at: string;
}

export interface RoleItem {
  id: number;
  slug: string;
  name: string;
  description: string | null;
  is_system: boolean;
  is_active: boolean;
  permissions: string[];
}

export interface PermissionItem {
  id: number;
  code: string;
  module: string;
  action: string;
  description: string;
}

export interface AuditLogItem {
  id: number;
  user_id: number | null;
  action: string;
  entity_type: string;
  entity_id: string;
  reason: string | null;
  ip_address: string | null;
  created_at: string;
}
