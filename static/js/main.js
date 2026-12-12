const state = {
    activeTab: "all",
    searchQuery: "",
    category: "all",
    sort: "date_asc",
    events: [],
    registrations: [],
    pendingConfirmAction: null,
};

const els = {
    healthBadge: document.getElementById("healthBadge"),
    healthText: document.getElementById("healthText"),
    statTotalEvents: document.getElementById("statTotalEvents"),
    statUpcomingEvents: document.getElementById("statUpcomingEvents"),
    statTotalRegistrations: document.getElementById("statTotalRegistrations"),
    statUtilization: document.getElementById("statUtilization"),
    tabs: document.querySelectorAll(".tab-btn"),
    searchInput: document.getElementById("searchInput"),
    categoryFilter: document.getElementById("categoryFilter"),
    sortSelect: document.getElementById("sortSelect"),
    eventFilterGroup: document.getElementById("eventFilterGroup"),
    resetFiltersBtn: document.getElementById("resetFiltersBtn"),
    eventsSection: document.getElementById("eventsSection"),
    eventsGrid: document.getElementById("eventsGrid"),
    eventsEmptyState: document.getElementById("eventsEmptyState"),
    emptyTitle: document.getElementById("emptyTitle"),
    emptyMessage: document.getElementById("emptyMessage"),
    participantsSection: document.getElementById("participantsSection"),
    participantsTableBody: document.getElementById("participantsTableBody"),
    participantsEmptyState: document.getElementById("participantsEmptyState"),
    eventModal: document.getElementById("eventModal"),
    eventModalTitle: document.getElementById("eventModalTitle"),
    eventForm: document.getElementById("eventForm"),
    eventFormError: document.getElementById("eventFormError"),
    eventIdInput: document.getElementById("eventIdInput"),
    eventTitleInput: document.getElementById("eventTitleInput"),
    eventCategoryInput: document.getElementById("eventCategoryInput"),
    eventCapacityInput: document.getElementById("eventCapacityInput"),
    eventDateInput: document.getElementById("eventDateInput"),
    eventTimeInput: document.getElementById("eventTimeInput"),
    eventLocationInput: document.getElementById("eventLocationInput"),
    eventDescriptionInput: document.getElementById("eventDescriptionInput"),
    eventSubmitBtn: document.getElementById("eventSubmitBtn"),
    registerModal: document.getElementById("registerModal"),
    registerForm: document.getElementById("registerForm"),
    registerFormError: document.getElementById("registerFormError"),
    registerEventSelect: document.getElementById("registerEventSelect"),
    participantNameInput: document.getElementById("participantNameInput"),
    participantEmailInput: document.getElementById("participantEmailInput"),
    participantPhoneInput: document.getElementById("participantPhoneInput"),
    participantNotesInput: document.getElementById("participantNotesInput"),
    detailsModal: document.getElementById("detailsModal"),
    detailsModalTitle: document.getElementById("detailsModalTitle"),
    detailsModalMeta: document.getElementById("detailsModalMeta"),
    detailsDescription: document.getElementById("detailsDescription"),
    detailsParticipantCount: document.getElementById("detailsParticipantCount"),
    detailsParticipantsList: document.getElementById("detailsParticipantsList"),
    detailsRegisterBtn: document.getElementById("detailsRegisterBtn"),
    confirmModal: document.getElementById("confirmModal"),
    confirmModalTitle: document.getElementById("confirmModalTitle"),
    confirmModalMessage: document.getElementById("confirmModalMessage"),
    confirmActionBtn: document.getElementById("confirmActionBtn"),
    toastContainer: document.getElementById("toastContainer"),
};

function escapeHtml(value) {
    const div = document.createElement("div");
    div.textContent = value == null ? "" : String(value);
    return div.innerHTML;
}

function formatDate(isoDate) {
    if (!isoDate) return "";
    const [year, month, day] = isoDate.split("-").map(Number);
    const dt = new Date(year, month - 1, day);
    return dt.toLocaleDateString(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric",
    });
}

function showToast(message, type = "success") {
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    els.toastContainer.appendChild(toast);
    setTimeout(() => {
        toast.remove();
    }, 3200);
}

async function apiFetch(url, options = {}) {
    const response = await fetch(url, {
        headers: { "Content-Type": "application/json" },
        ...options,
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(payload.error || `Request failed (${response.status})`);
    }
    return payload;
}

function openModal(modalEl) {
    modalEl.classList.remove("hidden");
}

function closeModal(modalEl) {
    modalEl.classList.add("hidden");
}

function closeAllModals() {
    [els.eventModal, els.registerModal, els.detailsModal, els.confirmModal].forEach(closeModal);
}

async function checkHealth() {
    try {
        const data = await apiFetch("/health");
        els.healthBadge.classList.remove("unhealthy");
        els.healthBadge.classList.add("healthy");
        els.healthText.textContent = data.status === "healthy" ? "System Healthy" : "Degraded";
    } catch {
        els.healthBadge.classList.remove("healthy");
        els.healthBadge.classList.add("unhealthy");
        els.healthText.textContent = "Offline";
    }
}

async function loadStats() {
    try {
        const stats = await apiFetch("/api/stats");
        els.statTotalEvents.textContent = stats.total_events;
        els.statUpcomingEvents.textContent = stats.upcoming_events;
        els.statTotalRegistrations.textContent = stats.total_registrations;
        const utilization = stats.total_capacity > 0
            ? Math.round((stats.total_registrations / stats.total_capacity) * 100)
            : 0;
        els.statUtilization.textContent = `${utilization}%`;
    } catch (err) {
        showToast(err.message, "error");
    }
}

async function loadEvents() {
    const params = new URLSearchParams();
    if (state.searchQuery) params.set("q", state.searchQuery);
    if (state.category && state.category !== "all") params.set("category", state.category);
    if (state.activeTab === "upcoming" || state.activeTab === "past") {
        params.set("status", state.activeTab);
    }
    params.set("sort", state.sort);

    const data = await apiFetch(`/api/events?${params.toString()}`);
    state.events = data.events || [];
    renderEvents();
}

async function loadAllRegistrations() {
    const params = new URLSearchParams();
    if (state.searchQuery) params.set("q", state.searchQuery);
    const data = await apiFetch(`/api/registrations?${params.toString()}`);
    state.registrations = data.registrations || [];
    renderParticipantsTable();
}

async function refreshActiveView() {
    await loadStats();
    if (state.activeTab === "participants") {
        els.eventsSection.classList.add("hidden");
        els.participantsSection.classList.remove("hidden");
        els.eventFilterGroup.classList.add("hidden");
        els.searchInput.placeholder = "Search participants by name, email, or event...";
        await loadAllRegistrations();
    } else {
        els.participantsSection.classList.add("hidden");
        els.eventsSection.classList.remove("hidden");
        els.eventFilterGroup.classList.remove("hidden");
        els.searchInput.placeholder = "Search events by title, description, or location...";
        await loadEvents();
    }
}

function renderEvents() {
    if (state.events.length === 0) {
        els.eventsGrid.innerHTML = "";
        els.eventsEmptyState.classList.remove("hidden");
        if (state.searchQuery || state.category !== "all") {
            els.emptyTitle.textContent = "No matching events";
            els.emptyMessage.textContent = "Try adjusting your search query or clearing active filters.";
        } else if (state.activeTab === "upcoming") {
            els.emptyTitle.textContent = "No upcoming events";
            els.emptyMessage.textContent = "Schedule a new upcoming event or load sample events.";
        } else if (state.activeTab === "past") {
            els.emptyTitle.textContent = "No past events";
            els.emptyMessage.textContent = "Completed events will appear here after their scheduled date.";
        } else {
            els.emptyTitle.textContent = "No events yet";
            els.emptyMessage.textContent = "Create your first event or load sample data to explore the dashboard.";
        }
        return;
    }

    els.eventsEmptyState.classList.add("hidden");
    els.eventsGrid.innerHTML = state.events.map((ev) => {
        const pct = ev.capacity > 0 ? Math.min(100, Math.round((ev.registered_count / ev.capacity) * 100)) : 0;
        const fillClass = ev.is_full ? "full" : pct >= 80 ? "near-full" : "";
        let statusBadge = ev.is_upcoming
            ? `<span class="badge badge-upcoming">Upcoming</span>`
            : `<span class="badge badge-past">Past</span>`;
        if (ev.is_full) {
            statusBadge = `<span class="badge badge-full">Full</span>`;
        }

        const registerBtnLabel = ev.is_full ? "Event Full" : "Register";
        const registerDisabled = ev.is_full ? "disabled" : "";

        return `
            <article class="event-card" data-event-id="${ev.id}">
                <div class="event-card-top">
                    <span class="badge badge-category">${escapeHtml(ev.category)}</span>
                    ${statusBadge}
                </div>

                <div>
                    <h3 class="event-title">${escapeHtml(ev.title)}</h3>
                    <p class="event-description">${escapeHtml(ev.description || "No description provided.")}</p>
                </div>

                <div class="event-meta">
                    <div class="event-meta-row">
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                            <rect x="3" y="4" width="18" height="18" rx="2"></rect>
                            <line x1="16" y1="2" x2="16" y2="6"></line>
                            <line x1="8" y1="2" x2="8" y2="6"></line>
                            <line x1="3" y1="10" x2="21" y2="10"></line>
                        </svg>
                        <span>${escapeHtml(formatDate(ev.event_date))} &bull; ${escapeHtml(ev.event_time)}</span>
                    </div>
                    <div class="event-meta-row">
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                            <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path>
                            <circle cx="12" cy="10" r="3"></circle>
                        </svg>
                        <span>${escapeHtml(ev.location)}</span>
                    </div>
                </div>

                <div class="capacity-block">
                    <div class="capacity-labels">
                        <span>${ev.registered_count} / ${ev.capacity} registered</span>
                        <span>${ev.spots_left} spots left</span>
                    </div>
                    <div class="progress-track">
                        <div class="progress-fill ${fillClass}" style="width: ${pct}%"></div>
                    </div>
                </div>

                <div class="event-actions">
                    <div class="event-actions-left">
                        <button class="btn btn-primary btn-sm js-register-btn" data-id="${ev.id}" ${registerDisabled} type="button">
                            ${registerBtnLabel}
                        </button>
                        <button class="btn btn-secondary btn-sm js-details-btn" data-id="${ev.id}" type="button">
                            Participants (${ev.registered_count})
                        </button>
                    </div>
                    <div class="event-actions-right">
                        <button class="btn btn-ghost btn-sm js-edit-btn" data-id="${ev.id}" type="button">Edit</button>
                        <button class="btn btn-danger-soft btn-sm js-delete-btn" data-id="${ev.id}" type="button">Delete</button>
                    </div>
                </div>
            </article>
        `;
    }).join("");
}

function renderParticipantsTable() {
    if (state.registrations.length === 0) {
        els.participantsTableBody.innerHTML = "";
        els.participantsEmptyState.classList.remove("hidden");
        return;
    }

    els.participantsEmptyState.classList.add("hidden");
    els.participantsTableBody.innerHTML = state.registrations.map((reg) => `
        <tr>
            <td><strong>${escapeHtml(reg.participant_name)}</strong></td>
            <td>${escapeHtml(reg.participant_email)}</td>
            <td>${escapeHtml(reg.phone || "—")}</td>
            <td>${escapeHtml(reg.event_title || "")}</td>
            <td>${escapeHtml(formatDate(reg.event_date))}</td>
            <td>${escapeHtml(reg.notes || "—")}</td>
            <td class="text-right">
                <button class="btn btn-danger-soft btn-sm js-cancel-reg-btn" data-reg-id="${reg.id}" data-name="${escapeHtml(reg.participant_name)}" type="button">
                    Remove
                </button>
            </td>
        </tr>
    `).join("");
}

function openCreateEventModal() {
    els.eventForm.reset();
    els.eventIdInput.value = "";
    els.eventModalTitle.textContent = "Create New Event";
    els.eventSubmitBtn.textContent = "Create Event";
    els.eventFormError.classList.add("hidden");

    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    els.eventDateInput.value = tomorrow.toISOString().split("T")[0];
    els.eventTimeInput.value = "09:00";
    els.eventCapacityInput.value = "100";
    openModal(els.eventModal);
    els.eventTitleInput.focus();
}

function openEditEventModal(eventId) {
    const ev = state.events.find((item) => item.id === eventId);
    if (!ev) return;

    els.eventFormError.classList.add("hidden");
    els.eventIdInput.value = ev.id;
    els.eventTitleInput.value = ev.title;
    els.eventCategoryInput.value = ev.category;
    els.eventCapacityInput.value = ev.capacity;
    els.eventDateInput.value = ev.event_date;
    els.eventTimeInput.value = ev.event_time;
    els.eventLocationInput.value = ev.location;
    els.eventDescriptionInput.value = ev.description || "";
    els.eventModalTitle.textContent = "Edit Event";
    els.eventSubmitBtn.textContent = "Save Changes";
    openModal(els.eventModal);
}

async function openRegisterModal(preselectedEventId = null) {
    els.registerForm.reset();
    els.registerFormError.classList.add("hidden");

    const data = await apiFetch("/api/events?sort=date_asc");
    const availableEvents = (data.events || []).filter((e) => !e.is_full);

    if (availableEvents.length === 0) {
        showToast("No events with open capacity are available. Create an event first.", "error");
        return;
    }

    els.registerEventSelect.innerHTML = availableEvents.map((ev) => `
        <option value="${ev.id}">
            ${escapeHtml(ev.title)} (${escapeHtml(formatDate(ev.event_date))} — ${ev.spots_left} spots left)
        </option>
    `).join("");

    if (preselectedEventId) {
        els.registerEventSelect.value = String(preselectedEventId);
    }

    openModal(els.registerModal);
    els.participantNameInput.focus();
}

async function openEventDetailsModal(eventId) {
    try {
        const data = await apiFetch(`/api/events/${eventId}`);
        const ev = data.event;
        const regs = data.registrations || [];

        els.detailsModalTitle.textContent = ev.title;
        els.detailsModalMeta.textContent = `${ev.category} • ${formatDate(ev.event_date)} at ${ev.event_time} • ${ev.location}`;
        els.detailsDescription.textContent = ev.description || "No description provided for this event.";
        els.detailsParticipantCount.textContent = regs.length;

        els.detailsRegisterBtn.disabled = ev.is_full;
        els.detailsRegisterBtn.onclick = () => {
            closeModal(els.detailsModal);
            openRegisterModal(ev.id);
        };

        if (regs.length === 0) {
            els.detailsParticipantsList.innerHTML = `<p class="modal-subtitle">No participants registered yet.</p>`;
        } else {
            els.detailsParticipantsList.innerHTML = regs.map((reg) => `
                <div class="participant-item">
                    <div class="participant-info">
                        <strong>${escapeHtml(reg.participant_name)}</strong>
                        <span>${escapeHtml(reg.participant_email)}${reg.phone ? ` • ${escapeHtml(reg.phone)}` : ""}</span>
                        ${reg.notes ? `<span>Note: ${escapeHtml(reg.notes)}</span>` : ""}
                    </div>
                    <button class="btn btn-danger-soft btn-sm js-details-remove-reg" data-reg-id="${reg.id}" data-event-id="${ev.id}" type="button">
                        Remove
                    </button>
                </div>
            `).join("");
        }

        openModal(els.detailsModal);
    } catch (err) {
        showToast(err.message, "error");
    }
}

function openConfirmDelete(title, message, onConfirm) {
    els.confirmModalTitle.textContent = title;
    els.confirmModalMessage.textContent = message;
    state.pendingConfirmAction = onConfirm;
    openModal(els.confirmModal);
}

// Event Listeners
document.getElementById("openCreateEventBtn").addEventListener("click", openCreateEventModal);
document.getElementById("emptyCreateBtn").addEventListener("click", openCreateEventModal);
document.getElementById("openRegisterGlobalBtn").addEventListener("click", () => openRegisterModal());

async function handleSeedData() {
    try {
        const res = await apiFetch("/api/demo", { method: "POST" });
        showToast(res.message, res.seeded ? "success" : "error");
        await refreshActiveView();
    } catch (err) {
        showToast(err.message, "error");
    }
}

document.getElementById("seedBtn").addEventListener("click", handleSeedData);
document.getElementById("emptySeedBtn").addEventListener("click", handleSeedData);

els.tabs.forEach((btn) => {
    btn.addEventListener("click", async () => {
        els.tabs.forEach((b) => {
            b.classList.remove("active");
            b.setAttribute("aria-selected", "false");
        });
        btn.classList.add("active");
        btn.setAttribute("aria-selected", "true");
        state.activeTab = btn.dataset.tab;
        await refreshActiveView();
    });
});

let searchTimer = null;
els.searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(async () => {
        state.searchQuery = els.searchInput.value.trim();
        await refreshActiveView();
    }, 200);
});

els.categoryFilter.addEventListener("change", async () => {
    state.category = els.categoryFilter.value;
    await refreshActiveView();
});

els.sortSelect.addEventListener("change", async () => {
    state.sort = els.sortSelect.value;
    await refreshActiveView();
});

els.resetFiltersBtn.addEventListener("click", async () => {
    state.searchQuery = "";
    state.category = "all";
    state.sort = "date_asc";
    els.searchInput.value = "";
    els.categoryFilter.value = "all";
    els.sortSelect.value = "date_asc";
    await refreshActiveView();
});

els.eventsGrid.addEventListener("click", (e) => {
    const regBtn = e.target.closest(".js-register-btn");
    if (regBtn) {
        openRegisterModal(Number(regBtn.dataset.id));
        return;
    }

    const detailsBtn = e.target.closest(".js-details-btn");
    if (detailsBtn) {
        openEventDetailsModal(Number(detailsBtn.dataset.id));
        return;
    }

    const editBtn = e.target.closest(".js-edit-btn");
    if (editBtn) {
        openEditEventModal(Number(editBtn.dataset.id));
        return;
    }

    const deleteBtn = e.target.closest(".js-delete-btn");
    if (deleteBtn) {
        const eventId = Number(deleteBtn.dataset.id);
        const ev = state.events.find((item) => item.id === eventId);
        const title = ev ? ev.title : "this event";
        openConfirmDelete(
            "Delete Event",
            `Are you sure you want to delete "${title}"? All associated participant registrations will also be removed.`,
            async () => {
                await apiFetch(`/api/events/${eventId}`, { method: "DELETE" });
                showToast("Event deleted.");
                await refreshActiveView();
            }
        );
    }
});

els.participantsTableBody.addEventListener("click", (e) => {
    const cancelBtn = e.target.closest(".js-cancel-reg-btn");
    if (!cancelBtn) return;

    const regId = Number(cancelBtn.dataset.regId);
    const name = cancelBtn.dataset.name || "this participant";
    openConfirmDelete(
        "Remove Participant",
        `Cancel registration for ${name}?`,
        async () => {
            await apiFetch(`/api/registrations/${regId}`, { method: "DELETE" });
            showToast("Registration removed.");
            await refreshActiveView();
        }
    );
});

els.detailsParticipantsList.addEventListener("click", async (e) => {
    const btn = e.target.closest(".js-details-remove-reg");
    if (!btn) return;
    const regId = Number(btn.dataset.regId);
    const eventId = Number(btn.dataset.eventId);

    try {
        await apiFetch(`/api/registrations/${regId}`, { method: "DELETE" });
        showToast("Registration removed.");
        await openEventDetailsModal(eventId);
        await refreshActiveView();
    } catch (err) {
        showToast(err.message, "error");
    }
});

els.eventForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    els.eventFormError.classList.add("hidden");

    const eventId = els.eventIdInput.value.trim();
    const payload = {
        title: els.eventTitleInput.value.trim(),
        category: els.eventCategoryInput.value,
        capacity: Number(els.eventCapacityInput.value),
        event_date: els.eventDateInput.value,
        event_time: els.eventTimeInput.value || "09:00",
        location: els.eventLocationInput.value.trim(),
        description: els.eventDescriptionInput.value.trim(),
    };

    try {
        if (eventId) {
            await apiFetch(`/api/events/${eventId}`, {
                method: "PUT",
                body: JSON.stringify(payload),
            });
            showToast("Event updated successfully.");
        } else {
            await apiFetch("/api/events", {
                method: "POST",
                body: JSON.stringify(payload),
            });
            showToast("Event created successfully.");
        }
        closeModal(els.eventModal);
        await refreshActiveView();
    } catch (err) {
        els.eventFormError.textContent = err.message;
        els.eventFormError.classList.remove("hidden");
    }
});

els.registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    els.registerFormError.classList.add("hidden");

    const eventId = els.registerEventSelect.value;
    const payload = {
        participant_name: els.participantNameInput.value.trim(),
        participant_email: els.participantEmailInput.value.trim(),
        phone: els.participantPhoneInput.value.trim(),
        notes: els.participantNotesInput.value.trim(),
    };

    try {
        await apiFetch(`/api/events/${eventId}/registrations`, {
            method: "POST",
            body: JSON.stringify(payload),
        });
        showToast("Participant registered successfully.");
        closeModal(els.registerModal);
        await refreshActiveView();
    } catch (err) {
        els.registerFormError.textContent = err.message;
        els.registerFormError.classList.remove("hidden");
    }
});

els.confirmActionBtn.addEventListener("click", async () => {
    if (!state.pendingConfirmAction) return;
    const action = state.pendingConfirmAction;
    state.pendingConfirmAction = null;
    closeModal(els.confirmModal);
    try {
        await action();
    } catch (err) {
        showToast(err.message, "error");
    }
});

document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
        const targetId = btn.getAttribute("data-close-modal");
        closeModal(document.getElementById(targetId));
    });
});

document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) closeModal(backdrop);
    });
});

document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeAllModals();
});

// Initial bootstrap
checkHealth();
refreshActiveView();
