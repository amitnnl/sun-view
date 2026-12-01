"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Plus, Sparkles, Wrench } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api-client";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";
import type { HousekeepingTask, MaintenanceRequest, Room } from "@/types/erp";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";
import { TableSkeleton } from "@/components/ui/skeleton";

export default function HousekeepingDashboardPage() {
  const queryClient = useQueryClient();
  const { user, activePropertyId } = useAuthStore();

  const [taskOpen, setTaskOpen] = React.useState(false);
  const [maintOpen, setMaintOpen] = React.useState(false);

  const [taskRoomId, setTaskRoomId] = React.useState("");
  const [taskType, setTaskType] = React.useState("STAYOVER_CLEAN");
  const [taskPriority, setTaskPriority] = React.useState("NORMAL");
  const [taskNotes, setTaskNotes] = React.useState("");

  const [mRoomId, setMRoomId] = React.useState("");
  const [mTitle, setMTitle] = React.useState("");
  const [mDesc, setMDesc] = React.useState("");
  const [mPriority, setMPriority] = React.useState("HIGH");
  const [mBlocksSale, setMBlocksSale] = React.useState(true);

  const roomsQuery = useQuery({
    queryKey: ["rooms", activePropertyId],
    queryFn: () => apiRequest<Room[]>(`/rooms?property_id=${activePropertyId}`),
  });

  const tasksQuery = useQuery({
    queryKey: ["housekeeping", activePropertyId],
    queryFn: () =>
      apiRequest<HousekeepingTask[]>(`/housekeeping/tasks?property_id=${activePropertyId}`),
    enabled: hasPermission(user, "housekeeping:view"),
  });

  const maintQuery = useQuery({
    queryKey: ["maintenance", activePropertyId],
    queryFn: () =>
      apiRequest<MaintenanceRequest[]>(`/maintenance?property_id=${activePropertyId}`),
    enabled: hasPermission(user, "maintenance:view"),
  });

  const roomMap = React.useMemo(() => {
    const m = new Map<number, Room>();
    for (const r of roomsQuery.data ?? []) m.set(r.id, r);
    return m;
  }, [roomsQuery.data]);

  const handleTaskAction = async (taskId: number, status: string) => {
    try {
      await apiRequest(`/housekeeping/tasks/${taskId}/status`, {
        method: "PATCH",
        body: { status },
      });
      toast.success(`Task #${taskId} moved to ${status}`);
      await queryClient.invalidateQueries({ queryKey: ["housekeeping"] });
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update task");
    }
  };

  const handleInspectApprove = async (taskId: number) => {
    try {
      await apiRequest("/housekeeping/inspections", {
        method: "POST",
        body: {
          housekeeping_task_id: taskId,
          result: "APPROVED",
          remarks: "Approved from Housekeeping Dashboard",
        },
      });
      toast.success("Room inspection approved — room is AVAILABLE.");
      await queryClient.invalidateQueries({ queryKey: ["housekeeping"] });
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Inspection failed");
    }
  };

  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/housekeeping/tasks", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          room_id: Number(taskRoomId),
          task_type: taskType,
          priority: taskPriority,
          notes: taskNotes.trim() || null,
        },
      });
      toast.success("Housekeeping task queued.");
      setTaskOpen(false);
      setTaskNotes("");
      await queryClient.invalidateQueries({ queryKey: ["housekeeping"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create task");
    }
  };

  const handleCreateMaint = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/maintenance", {
        method: "POST",
        body: {
          property_id: activePropertyId,
          room_id: mRoomId ? Number(mRoomId) : null,
          title: mTitle.trim(),
          description: mDesc.trim(),
          priority: mPriority,
          blocks_room_sale: mBlocksSale,
        },
      });
      toast.success("Maintenance ticket logged.");
      setMaintOpen(false);
      setMTitle("");
      setMDesc("");
      await queryClient.invalidateQueries({ queryKey: ["maintenance"] });
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create maintenance ticket");
    }
  };

  const handleResolveMaint = async (id: number) => {
    try {
      await apiRequest(`/maintenance/${id}`, {
        method: "PATCH",
        body: { status: "RESOLVED", resolution_notes: "Resolved and verified by engineering." },
      });
      toast.success("Maintenance ticket resolved.");
      await queryClient.invalidateQueries({ queryKey: ["maintenance"] });
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to resolve ticket");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Housekeeping & Engineering Operations"
        subtitle="Track room turnover cleaning, supervisor inspection gates, and out-of-order maintenance blocks."
        actions={
          <div className="flex gap-2">
            {hasPermission(user, "housekeeping:create") ? (
              <Button size="sm" onClick={() => setTaskOpen(true)}>
                <Plus className="h-4 w-4" />
                New Cleaning Task
              </Button>
            ) : null}
            {hasPermission(user, "maintenance:create") ? (
              <Button size="sm" variant="outline" onClick={() => setMaintOpen(true)}>
                <Wrench className="h-4 w-4" />
                Log Maintenance
              </Button>
            ) : null}
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Housekeeping Tasks */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary" />
              Room Cleaning & Inspection Queue
            </CardTitle>
            <CardDescription>
              Completed rooms require supervisor inspection before becoming AVAILABLE.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {tasksQuery.isLoading ? (
              <TableSkeleton rows={4} />
            ) : (tasksQuery.data ?? []).length === 0 ? (
              <p className="py-6 text-center text-xs text-muted-foreground">No housekeeping tasks.</p>
            ) : (
              (tasksQuery.data ?? []).map((t) => {
                const room = roomMap.get(t.room_id);
                return (
                  <div key={t.id} className="rounded-lg border p-3 text-xs space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">
                        Room {room?.room_number ?? t.room_id} • {t.task_type}
                      </span>
                      <div className="flex gap-1.5">
                        <Badge status={t.priority}>{t.priority}</Badge>
                        <Badge status={t.status} />
                      </div>
                    </div>
                    {t.notes ? <p className="text-muted-foreground">{t.notes}</p> : null}
                    <div className="flex flex-wrap gap-1.5">
                      {hasPermission(user, "housekeeping:edit") && t.status === "PENDING" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => handleTaskAction(t.id, "IN_PROGRESS")}
                        >
                          Start Cleaning
                        </Button>
                      ) : null}
                      {hasPermission(user, "housekeeping:edit") &&
                      ["PENDING", "ASSIGNED", "IN_PROGRESS"].includes(t.status) ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => handleTaskAction(t.id, "COMPLETED")}
                        >
                          Mark Clean Done
                        </Button>
                      ) : null}
                      {hasPermission(user, "housekeeping:approve") && t.status === "COMPLETED" ? (
                        <Button size="sm" onClick={() => handleInspectApprove(t.id)}>
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Inspect & Approve
                        </Button>
                      ) : null}
                    </div>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>

        {/* Maintenance Tickets */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Wrench className="h-4 w-4 text-amber-500" />
              Maintenance & Engineering Tickets
            </CardTitle>
            <CardDescription>
              Tickets with sale blocking automatically take rooms out of availability quotes.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {maintQuery.isLoading ? (
              <TableSkeleton rows={4} />
            ) : (maintQuery.data ?? []).length === 0 ? (
              <p className="py-6 text-center text-xs text-muted-foreground">
                No open maintenance requests.
              </p>
            ) : (
              (maintQuery.data ?? []).map((m) => {
                const room = m.room_id ? roomMap.get(m.room_id) : undefined;
                return (
                  <div key={m.id} className="rounded-lg border p-3 text-xs space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">
                        {m.title} {room ? `(Room ${room.room_number})` : ""}
                      </span>
                      <div className="flex gap-1.5">
                        {m.blocks_room_sale ? <Badge status="BLOCKED">BLOCKS SALE</Badge> : null}
                        <Badge status={m.status} />
                      </div>
                    </div>
                    <p className="text-muted-foreground">{m.description}</p>
                    {hasPermission(user, "maintenance:edit") &&
                    !["RESOLVED", "CLOSED", "CANCELLED"].includes(m.status) ? (
                      <Button size="sm" variant="outline" onClick={() => handleResolveMaint(m.id)}>
                        Mark Resolved
                      </Button>
                    ) : null}
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>
      </div>

      {/* New Task Dialog */}
      <Dialog open={taskOpen} onOpenChange={setTaskOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create Housekeeping Task</DialogTitle>
            <DialogDescription>Assign room cleaning to housekeeping staff.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateTask} className="space-y-3">
            <div className="space-y-1">
              <Label>Room</Label>
              <NativeSelect
                value={taskRoomId}
                onChange={(e) => setTaskRoomId(e.target.value)}
                required
              >
                <option value="">Select room...</option>
                {(roomsQuery.data ?? []).map((r) => (
                  <option key={r.id} value={r.id}>
                    Room {r.room_number} ({r.housekeeping_status})
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Task Type</Label>
                <NativeSelect value={taskType} onChange={(e) => setTaskType(e.target.value)}>
                  <option value="CHECKOUT_CLEAN">CHECKOUT_CLEAN</option>
                  <option value="STAYOVER_CLEAN">STAYOVER_CLEAN</option>
                  <option value="DEEP_CLEAN">DEEP_CLEAN</option>
                  <option value="TURNDOWN">TURNDOWN</option>
                </NativeSelect>
              </div>
              <div className="space-y-1">
                <Label>Priority</Label>
                <NativeSelect
                  value={taskPriority}
                  onChange={(e) => setTaskPriority(e.target.value)}
                >
                  <option value="LOW">LOW</option>
                  <option value="NORMAL">NORMAL</option>
                  <option value="HIGH">HIGH</option>
                  <option value="URGENT">URGENT</option>
                </NativeSelect>
              </div>
            </div>
            <div className="space-y-1">
              <Label>Notes</Label>
              <Input value={taskNotes} onChange={(e) => setTaskNotes(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setTaskOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Create Task</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* New Maintenance Dialog */}
      <Dialog open={maintOpen} onOpenChange={setMaintOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Log Maintenance Request</DialogTitle>
            <DialogDescription>Report room or property facility engineering work.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateMaint} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>Room (Optional)</Label>
                <NativeSelect value={mRoomId} onChange={(e) => setMRoomId(e.target.value)}>
                  <option value="">General Area</option>
                  {(roomsQuery.data ?? []).map((r) => (
                    <option key={r.id} value={r.id}>
                      Room {r.room_number}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="space-y-1">
                <Label>Priority</Label>
                <NativeSelect value={mPriority} onChange={(e) => setMPriority(e.target.value)}>
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                  <option value="CRITICAL">CRITICAL</option>
                </NativeSelect>
              </div>
            </div>
            <div className="space-y-1">
              <Label>Issue Title</Label>
              <Input value={mTitle} onChange={(e) => setMTitle(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label>Description</Label>
              <Textarea value={mDesc} onChange={(e) => setMDesc(e.target.value)} required />
            </div>
            <label className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={mBlocksSale}
                onChange={(e) => setMBlocksSale(e.target.checked)}
              />
              Blocks Room Sale (Marks room UNDER_MAINTENANCE)
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setMaintOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Submit Ticket</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
