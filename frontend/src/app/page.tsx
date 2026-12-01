"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { addDays, format } from "date-fns";
import {
  BedDouble,
  Building2,
  CalendarCheck2,
  CheckCircle2,
  ExternalLink,
  LogIn,
  Mail,
  MapPin,
  Phone,
  Sparkles,
  Users,
  UtensilsCrossed,
} from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { formatCurrency } from "@/lib/formatters";
import type { AvailableRoomQuote } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface PublicOverview {
  property: {
    id: number;
    name: string;
    legal_entity_name: string;
    address_line1: string;
    city: string;
    state: string;
    postal_code: string;
    country: string;
    phone: string;
    email: string;
    checkin_time: string;
    checkout_time: string;
  };
  room_types: Array<{
    id: number;
    code: string;
    name: string;
    category: string;
    bed_configuration: string;
    max_total_occupancy: number;
    base_price: string;
    description: string | null;
  }>;
  outlets: Array<{
    id: number;
    code: string;
    name: string;
    outlet_type: string;
  }>;
  featured_menu: Array<{
    id: number;
    outlet_id: number;
    name: string;
    dietary_type: string;
    selling_price: string;
    description: string | null;
  }>;
}

export default function HotelSunPlazaWebsitePage() {
  const todayStr = format(new Date(), "yyyy-MM-dd");
  const tomorrowStr = format(addDays(new Date(), 1), "yyyy-MM-dd");

  // Room availability & booking form state
  const [checkIn, setCheckIn] = React.useState(todayStr);
  const [checkOut, setCheckOut] = React.useState(tomorrowStr);
  const [selectedRoomTypeId, setSelectedRoomTypeId] = React.useState<string>("");
  const [adults, setAdults] = React.useState(2);
  const [guestName, setGuestName] = React.useState("");
  const [guestPhone, setGuestPhone] = React.useState("");
  const [guestEmail, setGuestEmail] = React.useState("");
  const [specialReq, setSpecialReq] = React.useState("");
  const [bookingConfirm, setBookingConfirm] = React.useState<{
    booking_ref: string;
    room_number: string;
    room_type_name: string;
    estimated_total: string;
  } | null>(null);
  const [submittingRoom, setSubmittingRoom] = React.useState(false);

  // Dining table reservation form state
  const [tableGuestName, setTableGuestName] = React.useState("");
  const [tableGuestPhone, setTableGuestPhone] = React.useState("");
  const [partySize, setPartySize] = React.useState(4);
  const [diningDate, setDiningDate] = React.useState(todayStr);
  const [diningTime, setDiningTime] = React.useState("19:30");
  const [tableConfirm, setTableConfirm] = React.useState<{
    reservation_code: string;
    outlet_name: string;
  } | null>(null);
  const [submittingTable, setSubmittingTable] = React.useState(false);

  const overviewQuery = useQuery({
    queryKey: ["public-property"],
    queryFn: () => apiRequest<PublicOverview>("/public/property", { skipAuth: true }),
  });

  const availabilityQuery = useQuery({
    queryKey: ["public-availability", checkIn, checkOut, selectedRoomTypeId, adults],
    queryFn: () =>
      apiRequest<AvailableRoomQuote[]>(
        `/public/availability?check_in_date=${checkIn}&check_out_date=${checkOut}&adults=${adults}${
          selectedRoomTypeId ? `&room_type_id=${selectedRoomTypeId}` : ""
        }`,
        { skipAuth: true },
      ),
    enabled: Boolean(checkIn && checkOut && checkOut > checkIn),
  });

  const handleBookRoom = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingRoom(true);
    try {
      const res = await apiRequest<{
        booking_ref: string;
        room_number: string;
        room_type_name: string;
        estimated_total: string;
      }>("/public/reservations", {
        method: "POST",
        skipAuth: true,
        body: {
          full_name: guestName.trim(),
          mobile_number: guestPhone.trim(),
          email: guestEmail.trim() || null,
          room_type_id: selectedRoomTypeId ? Number(selectedRoomTypeId) : null,
          check_in_date: checkIn,
          check_out_date: checkOut,
          adults,
          special_requests: specialReq.trim() || null,
          idempotency_key: `web-${Date.now()}`,
        },
      });
      setBookingConfirm(res);
      toast.success(`Room reserved! Confirmation Ref: ${res.booking_ref}`);
      setGuestName("");
      setGuestPhone("");
      setGuestEmail("");
      setSpecialReq("");
      await availabilityQuery.refetch();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not complete room booking");
    } finally {
      setSubmittingRoom(false);
    }
  };

  const handleBookTable = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingTable(true);
    try {
      const startParts = diningTime.split(":").map(Number);
      const endHour = String((startParts[0] + 1) % 24).padStart(2, "0");
      const endMin = String((startParts[1] + 30) % 60).padStart(2, "0");
      const res = await apiRequest<{ reservation_code: string; outlet_name: string }>(
        "/public/table-reservations",
        {
          method: "POST",
          skipAuth: true,
          body: {
            customer_name: tableGuestName.trim(),
            customer_phone: tableGuestPhone.trim(),
            party_size: partySize,
            reservation_date: diningDate,
            start_time: `${diningTime}:00`,
            end_time: `${endHour}:${endMin}:00`,
          },
        },
      );
      setTableConfirm(res);
      toast.success(`Dining table reserved! Code: ${res.reservation_code}`);
      setTableGuestName("");
      setTableGuestPhone("");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to reserve dining table");
    } finally {
      setSubmittingTable(false);
    }
  };

  const prop = overviewQuery.data?.property;
  const quotes = availabilityQuery.data ?? [];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Website Navbar */}
      <header className="sticky top-0 z-40 border-b border-amber-500/20 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-amber-500/15 text-amber-400">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <div className="text-base font-bold tracking-tight text-white">
                {prop?.name ?? "Hotel Sun Plaza"}
              </div>
              <div className="text-[11px] text-amber-300/80">Narnaul • Haryana</div>
            </div>
          </div>

          <nav className="hidden items-center gap-6 text-sm text-slate-300 md:flex">
            <a href="#rooms" className="hover:text-amber-400">
              Rooms & Suites
            </a>
            <a href="#dining" className="hover:text-amber-400">
              Dining & Banquets
            </a>
            <a href="#book" className="hover:text-amber-400">
              Book Direct
            </a>
            <a
              href="https://hotelsunplaza.in/"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 hover:text-amber-400"
            >
              WordPress Site <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </nav>

          <div className="flex items-center gap-2">
            <Button asChild size="sm" variant="outline" className="border-amber-500/40 bg-transparent text-amber-300 hover:bg-amber-500/10">
              <Link href="/login">
                <LogIn className="h-4 w-4" />
                Staff ERP Login
              </Link>
            </Button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-800 bg-gradient-to-br from-slate-950 via-slate-900 to-amber-950/30 py-16 sm:py-24">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 sm:px-6 lg:grid-cols-12 lg:items-center">
          <div className="space-y-6 lg:col-span-7">
            <Badge className="border-amber-500/30 bg-amber-500/10 text-amber-300">
              Luxury Hospitality & Dining • Mahavir Chowk, Narnaul
            </Badge>
            <h1 className="text-4xl font-extrabold tracking-tight text-white sm:text-5xl">
              Welcome to <span className="text-amber-400">{prop?.name ?? "Hotel Sun Plaza"}</span>
            </h1>
            <p className="max-w-2xl text-base leading-relaxed text-slate-300">
              Ideally located on Delhi State Highway No. 26 at Sun Plaza Mall, offering
              well-appointed Deluxe Rooms, Executive Suites, multi-cuisine vegetarian & signature
              dining, and dedicated conference & banquet spaces.
            </p>
            <div className="flex flex-wrap gap-4 text-sm text-slate-300">
              <div className="flex items-center gap-2">
                <MapPin className="h-4 w-4 text-amber-400" />
                <span>
                  {prop
                    ? `${prop.address_line1}, ${prop.city}, ${prop.state} ${prop.postal_code}`
                    : "SH-26, Sun Plaza Mall, 2nd Floor, Mahavir Chowk, Narnaul, Haryana 123001"}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <Phone className="h-4 w-4 text-amber-400" />
                <span>{prop?.phone ?? "+91 94682 94700"}</span>
              </div>
              <div className="flex items-center gap-2">
                <Mail className="h-4 w-4 text-amber-400" />
                <span>{prop?.email ?? "hotelsunplazannl@gmail.com"}</span>
              </div>
            </div>
            <div className="flex flex-wrap gap-3 pt-2">
              <Button asChild size="lg" className="bg-amber-500 text-slate-950 hover:bg-amber-400">
                <a href="#book">
                  <CalendarCheck2 className="h-4 w-4" />
                  Book Your Stay
                </a>
              </Button>
              <Button
                asChild
                size="lg"
                variant="outline"
                className="border-slate-700 bg-slate-900/60 text-white hover:bg-slate-800"
              >
                <a href="#dining">
                  <UtensilsCrossed className="h-4 w-4" />
                  Reserve Dining Table
                </a>
              </Button>
            </div>
          </div>

          {/* Live Availability Card */}
          <div id="book" className="lg:col-span-5">
            <Card className="border-amber-500/30 bg-slate-900/95 text-slate-100 shadow-2xl">
              <CardHeader>
                <CardTitle className="text-lg text-amber-400">
                  Direct Online Room Reservation
                </CardTitle>
                <CardDescription className="text-slate-400">
                  Live inventory & GST-inclusive quotes synced directly with Hotel Sun Plaza ERP.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {bookingConfirm ? (
                  <div className="space-y-3 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-sm">
                    <div className="flex items-center gap-2 font-semibold text-emerald-300">
                      <CheckCircle2 className="h-5 w-5" />
                      Booking Confirmed: {bookingConfirm.booking_ref}
                    </div>
                    <div className="text-xs text-slate-300">
                      Room {bookingConfirm.room_number} ({bookingConfirm.room_type_name}) • Total{" "}
                      <strong>{formatCurrency(bookingConfirm.estimated_total)}</strong>
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      className="border-emerald-400/40 text-emerald-200"
                      onClick={() => setBookingConfirm(null)}
                    >
                      Book Another Room
                    </Button>
                  </div>
                ) : (
                  <form onSubmit={handleBookRoom} className="space-y-3">
                    <div className="grid grid-cols-2 gap-3">
                      <div className="space-y-1">
                        <Label className="text-slate-300">Check-In</Label>
                        <Input
                          type="date"
                          value={checkIn}
                          onChange={(e) => setCheckIn(e.target.value)}
                          className="border-slate-700 bg-slate-950 text-white"
                          required
                        />
                      </div>
                      <div className="space-y-1">
                        <Label className="text-slate-300">Check-Out</Label>
                        <Input
                          type="date"
                          value={checkOut}
                          onChange={(e) => setCheckOut(e.target.value)}
                          className="border-slate-700 bg-slate-950 text-white"
                          required
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <div className="space-y-1">
                        <Label className="text-slate-300">Room Category</Label>
                        <NativeSelect
                          value={selectedRoomTypeId}
                          onChange={(e) => setSelectedRoomTypeId(e.target.value)}
                          className="border-slate-700 bg-slate-950 text-white"
                        >
                          <option value="">Best Available Room</option>
                          {(overviewQuery.data?.room_types ?? []).map((rt) => (
                            <option key={rt.id} value={rt.id}>
                              {rt.name} ({formatCurrency(rt.base_price)})
                            </option>
                          ))}
                        </NativeSelect>
                      </div>
                      <div className="space-y-1">
                        <Label className="text-slate-300">Guests</Label>
                        <Input
                          type="number"
                          min={1}
                          max={6}
                          value={adults}
                          onChange={(e) => setAdults(Number(e.target.value))}
                          className="border-slate-700 bg-slate-950 text-white"
                        />
                      </div>
                    </div>

                    <div className="rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs">
                      {availabilityQuery.isLoading ? (
                        <span className="text-slate-400">Checking live room availability...</span>
                      ) : quotes.length > 0 ? (
                        <span className="text-emerald-400">
                          <strong>{quotes.length} room(s)</strong> available • Starting{" "}
                          <strong>{formatCurrency(quotes[0].total_estimate)}</strong> (incl. GST)
                        </span>
                      ) : (
                        <span className="text-rose-400">
                          No rooms open for these dates/category.
                        </span>
                      )}
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <Input
                        value={guestName}
                        onChange={(e) => setGuestName(e.target.value)}
                        placeholder="Full Name"
                        className="border-slate-700 bg-slate-950 text-white"
                        required
                      />
                      <Input
                        value={guestPhone}
                        onChange={(e) => setGuestPhone(e.target.value)}
                        placeholder="Mobile (+91...)"
                        className="border-slate-700 bg-slate-950 text-white"
                        required
                      />
                    </div>
                    <Input
                      type="email"
                      value={guestEmail}
                      onChange={(e) => setGuestEmail(e.target.value)}
                      placeholder="Email (optional)"
                      className="border-slate-700 bg-slate-950 text-white"
                    />
                    <Input
                      value={specialReq}
                      onChange={(e) => setSpecialReq(e.target.value)}
                      placeholder="Special requests (early check-in, extra bed...)"
                      className="border-slate-700 bg-slate-950 text-white"
                    />

                    <Button
                      type="submit"
                      className="w-full bg-amber-500 font-semibold text-slate-950 hover:bg-amber-400"
                      disabled={submittingRoom || quotes.length === 0}
                    >
                      {submittingRoom ? "Confirming Reservation..." : "Confirm Room Booking"}
                    </Button>
                  </form>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* Rooms & Suites Showcase */}
      <section id="rooms" className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="mb-8 flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
          <div>
            <h2 className="text-2xl font-bold text-white">Rooms & Executive Suites</h2>
            <p className="text-sm text-slate-400">
              Live tariffs synced from property PMS • Check-in {prop?.checkin_time.slice(0, 5) ?? "14:00"} • Check-out {prop?.checkout_time.slice(0, 5) ?? "11:00"}
            </p>
          </div>
        </div>
        <div className="grid gap-6 md:grid-cols-3">
          {(overviewQuery.data?.room_types ?? []).map((rt) => (
            <Card key={rt.id} className="border-slate-800 bg-slate-900 text-slate-100">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="flex items-center gap-2 text-lg text-white">
                    <BedDouble className="h-5 w-5 text-amber-400" />
                    {rt.name}
                  </CardTitle>
                  <Badge className="border-amber-500/30 bg-amber-500/10 text-amber-300">
                    {rt.category}
                  </Badge>
                </div>
                <CardDescription className="text-slate-400">
                  {rt.bed_configuration} • Max {rt.max_total_occupancy} guests
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-xs leading-relaxed text-slate-300">
                  {rt.description ?? "Modern hospitality suite tailored for business & family stays."}
                </p>
                <div className="flex items-center justify-between border-t border-slate-800 pt-3">
                  <div>
                    <div className="text-[11px] text-slate-400">Starting From</div>
                    <div className="text-lg font-bold text-amber-400">
                      {formatCurrency(rt.base_price)}
                      <span className="text-xs font-normal text-slate-400"> / night</span>
                    </div>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    className="border-amber-500/40 text-amber-300 hover:bg-amber-500/10"
                    onClick={() => {
                      setSelectedRoomTypeId(String(rt.id));
                      document.getElementById("book")?.scrollIntoView({ behavior: "smooth" });
                    }}
                  >
                    Select Room
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      {/* Dining, Banquet & Table Reservation */}
      <section id="dining" className="border-t border-slate-800 bg-slate-900/50 py-16">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 sm:px-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            <div className="flex items-center gap-2 text-amber-400">
              <UtensilsCrossed className="h-5 w-5" />
              <span className="text-sm font-semibold uppercase tracking-wider">
                {overviewQuery.data?.outlets[0]?.name ?? "Sun Plaza Multi-Cuisine Restaurant"}
              </span>
            </div>
            <h2 className="text-2xl font-bold text-white">
              Multi-Cuisine Dining & Banquet Spaces
            </h2>
            <p className="text-sm text-slate-300">
              Fresh vegetarian & signature Indian specialties, room service, and spacious banquet &
              conference halls for corporate meetings and private celebrations.
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              {(overviewQuery.data?.featured_menu ?? []).map((dish) => (
                <div
                  key={dish.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5"
                >
                  <div className="flex items-center justify-between font-semibold text-white">
                    <span>{dish.name}</span>
                    <span className="text-amber-400">{formatCurrency(dish.selling_price)}</span>
                  </div>
                  <div className="mt-1 flex items-center gap-2 text-xs text-slate-400">
                    <Badge className="border-slate-700 bg-slate-800 text-[10px] text-slate-200">
                      {dish.dietary_type}
                    </Badge>
                    <span>{dish.description ?? "Freshly prepared by our kitchen team."}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-5">
            <Card className="border-slate-800 bg-slate-950 text-slate-100">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base text-amber-400">
                  <Sparkles className="h-4 w-4" />
                  Reserve a Dining Table
                </CardTitle>
                <CardDescription className="text-slate-400">
                  Posts directly into the Restaurant Table Management calendar.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {tableConfirm ? (
                  <div className="space-y-3 rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-4 text-xs text-emerald-200">
                    <div className="font-semibold">
                      Table Reserved! Ref: {tableConfirm.reservation_code}
                    </div>
                    <div>Outlet: {tableConfirm.outlet_name}</div>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setTableConfirm(null)}
                    >
                      Make Another Booking
                    </Button>
                  </div>
                ) : (
                  <form onSubmit={handleBookTable} className="space-y-3">
                    <div className="grid grid-cols-2 gap-3">
                      <Input
                        value={tableGuestName}
                        onChange={(e) => setTableGuestName(e.target.value)}
                        placeholder="Guest Name"
                        className="border-slate-700 bg-slate-900 text-white"
                        required
                      />
                      <Input
                        value={tableGuestPhone}
                        onChange={(e) => setTableGuestPhone(e.target.value)}
                        placeholder="Phone Number"
                        className="border-slate-700 bg-slate-900 text-white"
                        required
                      />
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <div className="space-y-1">
                        <Label className="text-slate-400">Date</Label>
                        <Input
                          type="date"
                          value={diningDate}
                          onChange={(e) => setDiningDate(e.target.value)}
                          className="border-slate-700 bg-slate-900 text-white"
                          required
                        />
                      </div>
                      <div className="space-y-1">
                        <Label className="text-slate-400">Time</Label>
                        <Input
                          type="time"
                          value={diningTime}
                          onChange={(e) => setDiningTime(e.target.value)}
                          className="border-slate-700 bg-slate-900 text-white"
                          required
                        />
                      </div>
                      <div className="space-y-1">
                        <Label className="text-slate-400">Guests</Label>
                        <div className="relative">
                          <Users className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-500" />
                          <Input
                            type="number"
                            min={1}
                            max={30}
                            value={partySize}
                            onChange={(e) => setPartySize(Number(e.target.value))}
                            className="border-slate-700 bg-slate-900 pl-8 text-white"
                            required
                          />
                        </div>
                      </div>
                    </div>
                    <Button
                      type="submit"
                      className="w-full bg-amber-500 font-semibold text-slate-950 hover:bg-amber-400"
                      disabled={submittingTable}
                    >
                      {submittingTable ? "Booking Table..." : "Confirm Table Reservation"}
                    </Button>
                  </form>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-800 py-8 text-center text-xs text-slate-400">
        <div className="mx-auto max-w-7xl px-4">
          {prop?.name ?? "Hotel Sun Plaza"} • SH-26, Sun Plaza Mall, Mahavir Chowk, Narnaul, Haryana
          123001 •{" "}
          <Link href="/login" className="text-amber-400 hover:underline">
            Staff ERP Portal
          </Link>
        </div>
      </footer>
    </div>
  );
}
