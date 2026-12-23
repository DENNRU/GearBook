const ui = {
    equipmentList: document.getElementById("equipment-list"),
    equipmentCount: document.getElementById("equipment-count"),
    catalogMessage: document.getElementById("catalog-message"),
    catalogRetry: document.getElementById("catalog-retry"),
    selectedName: document.getElementById("selected-name"),
    selectedDescription: document.getElementById("selected-description"),
    workspace: document.getElementById("booking-workspace"),
    form: document.getElementById("booking-form"),
    startsAt: document.getElementById("starts-at"),
    endsAt: document.getElementById("ends-at"),
    createBooking: document.getElementById("create-booking"),
    bookingNotice: document.getElementById("booking-notice"),
    bookingList: document.getElementById("booking-list"),
    historyCount: document.getElementById("history-count"),
    historyMessage: document.getElementById("history-message"),
    historyNotice: document.getElementById("history-notice"),
    refreshBookings: document.getElementById("refresh-bookings"),
    timeZone: document.getElementById("time-zone"),
};

let selectedEquipment = null;
let historyRequest = 0;
let historyLoading = false;
let pendingAction = null;

const dateFormatter = new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short",
    hourCycle: "h23",
});

function createElement(tag, className, content) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (content !== undefined) element.textContent = content;
    return element;
}

function showMessage(element, message = "", isError = false) {
    element.textContent = message;
    element.classList.toggle("error", isError);
    element.hidden = !message;
}

async function requestJson(path, options) {
    const response = await fetch(path, options);
    if (!response.ok) {
        const error = new Error(`Request failed (${response.status})`);
        error.status = response.status;
        throw error;
    }
    return response.json();
}

function localInputValue(date) {
    const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
    return localDate.toISOString().slice(0, 16);
}

function readLocalTime(input) {
    const date = new Date(input.value);
    if (!input.value || Number.isNaN(date.getTime()) || localInputValue(date) !== input.value) {
        return null;
    }
    return date;
}

function setDefaultTimes() {
    const start = new Date();
    start.setHours(start.getHours() + 1, 0, 0);
    const end = new Date(start);
    end.setHours(end.getHours() + 1);
    ui.startsAt.value = localInputValue(start);
    ui.endsAt.value = localInputValue(end);
}

function updateControls() {
    const busy = pendingAction !== null;
    ui.startsAt.disabled = busy;
    ui.endsAt.disabled = busy;
    ui.createBooking.disabled = busy || !selectedEquipment;
    ui.createBooking.textContent = pendingAction === "create" ? "Creating booking..." : "Create booking";
    ui.refreshBookings.disabled = busy || historyLoading;
    ui.bookingList.setAttribute("aria-busy", String(historyLoading));
    document.querySelectorAll(".equipment-button, .cancel").forEach((button) => {
        button.disabled = busy;
    });
}

function renderEquipment(items) {
    ui.equipmentList.replaceChildren();
    items.forEach((item) => {
        const button = createElement("button", "equipment-button");
        button.type = "button";
        button.dataset.equipmentId = item.id;
        button.setAttribute("aria-pressed", "false");
        button.append(createElement("span", "equipment-name", item.name));
        if (item.description) {
            button.append(createElement("span", "equipment-description", item.description));
        }
        button.addEventListener("click", () => {
            selectEquipment(item);
            if (window.matchMedia("(max-width: 680px)").matches) {
                ui.selectedName.scrollIntoView({ block: "start" });
            }
        });

        const row = createElement("li");
        row.append(button);
        ui.equipmentList.append(row);
    });
}

async function loadEquipment() {
    ui.catalogRetry.hidden = true;
    showMessage(ui.catalogMessage, "Loading equipment...");
    try {
        const items = await requestJson("/equipment");
        renderEquipment(items);
        ui.equipmentCount.textContent = `${items.length} ${items.length === 1 ? "item" : "items"}`;
        if (items.length) {
            showMessage(ui.catalogMessage);
            selectEquipment(items[0]);
        } else {
            showMessage(ui.catalogMessage, "No equipment has been added yet.");
        }
    } catch {
        showMessage(ui.catalogMessage, "Could not load equipment. Please try again.", true);
        ui.catalogRetry.hidden = false;
    }
}

function selectEquipment(item) {
    if (pendingAction || selectedEquipment?.id === item.id) return;

    selectedEquipment = item;
    ui.selectedName.textContent = item.name;
    ui.selectedDescription.textContent = item.description || "";
    ui.selectedDescription.hidden = !item.description;
    ui.workspace.hidden = false;
    document.querySelectorAll(".equipment-button").forEach((button) => {
        button.setAttribute("aria-pressed", String(Number(button.dataset.equipmentId) === item.id));
    });
    showMessage(ui.bookingNotice);
    showMessage(ui.historyNotice);
    loadBookings();
}

function bookingDate(label, value) {
    const container = createElement("div", "booking-date");
    const time = createElement("time", "", dateFormatter.format(new Date(value)));
    time.dateTime = value;
    container.append(createElement("span", "", label), time);
    return container;
}

function renderBookings(bookings) {
    ui.bookingList.replaceChildren();
    bookings.forEach((booking) => {
        const row = createElement("li", "booking-row");
        const cancelled = Boolean(booking.cancelled_at);
        const status = createElement("span", "booking-status", cancelled ? "Cancelled" : "Active");
        status.classList.toggle("cancelled", cancelled);
        const action = createElement("div", "booking-action");

        if (!cancelled) {
            const button = createElement("button", "button cancel", "Cancel booking");
            button.type = "button";
            button.setAttribute("aria-label", `Cancel booking starting ${dateFormatter.format(new Date(booking.starts_at))}`);
            button.addEventListener("click", () => cancelBooking(booking));
            action.append(button);
        }

        row.append(bookingDate("Starts", booking.starts_at), bookingDate("Ends", booking.ends_at), status, action);
        ui.bookingList.append(row);
    });
}

async function loadBookings() {
    if (!selectedEquipment) return;

    const equipmentId = selectedEquipment.id;
    const requestId = ++historyRequest;
    historyLoading = true;
    ui.historyCount.textContent = "";
    ui.bookingList.replaceChildren();
    showMessage(ui.historyMessage, "Loading bookings...");
    updateControls();

    try {
        const bookings = await requestJson(`/equipment/${equipmentId}/bookings`);
        if (requestId !== historyRequest) return;

        renderBookings(bookings);
        ui.historyCount.textContent = `${bookings.length} ${bookings.length === 1 ? "booking" : "bookings"}`;
        showMessage(ui.historyMessage, bookings.length ? "" : "No bookings for this equipment yet.");
    } catch (error) {
        if (requestId !== historyRequest) return;
        const message = error.status === 404
            ? "This equipment is no longer available. Reload the page to update the catalog."
            : "Could not load bookings. Use Refresh to try again.";
        showMessage(ui.historyMessage, message, true);
    } finally {
        if (requestId === historyRequest) {
            historyLoading = false;
            updateControls();
        }
    }
}

function bookingError(error) {
    if (error.status === 409) {
        return "This equipment is already booked during that interval. Choose a different time.";
    }
    if (error.status === 422) {
        return "Check the booking dates and make sure the end is later than the start.";
    }
    if (error.status === 404) {
        return "This equipment is no longer available. Reload the page to update the catalog.";
    }
    return "Could not create the booking. Refresh the history before trying again.";
}

async function createBooking(event) {
    event.preventDefault();
    if (!selectedEquipment || pendingAction) return;

    const startsAt = readLocalTime(ui.startsAt);
    const endsAt = readLocalTime(ui.endsAt);
    if (!startsAt || !endsAt || startsAt >= endsAt) {
        showMessage(ui.bookingNotice, "Enter valid local times and make sure the end is later than the start.", true);
        return;
    }

    pendingAction = "create";
    showMessage(ui.bookingNotice);
    showMessage(ui.historyNotice);
    updateControls();
    try {
        await requestJson("/bookings", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                equipment_id: selectedEquipment.id,
                starts_at: startsAt.toISOString(),
                ends_at: endsAt.toISOString(),
            }),
        });
        showMessage(ui.bookingNotice, "Booking created successfully.");
        await loadBookings();
    } catch (error) {
        showMessage(ui.bookingNotice, bookingError(error), true);
        if (error.status === 409) await loadBookings();
    } finally {
        pendingAction = null;
        updateControls();
    }
}

async function cancelBooking(booking) {
    if (pendingAction) return;

    pendingAction = "cancel";
    showMessage(ui.historyNotice, "Cancelling booking...");
    showMessage(ui.bookingNotice);
    updateControls();
    try {
        await requestJson(`/bookings/${booking.id}/cancel`, { method: "POST" });
        showMessage(ui.historyNotice, "Booking cancelled successfully.");
        await loadBookings();
    } catch (error) {
        const message = error.status === 404
            ? "This booking could not be found. Refresh the history."
            : "Could not cancel the booking. Refresh the history before trying again.";
        showMessage(ui.historyNotice, message, true);
    } finally {
        pendingAction = null;
        updateControls();
    }
}

ui.timeZone.textContent = Intl.DateTimeFormat().resolvedOptions().timeZone || "Local time";
ui.form.addEventListener("submit", createBooking);
ui.catalogRetry.addEventListener("click", loadEquipment);
ui.refreshBookings.addEventListener("click", loadBookings);
setDefaultTimes();
loadEquipment();
