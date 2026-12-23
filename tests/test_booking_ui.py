import socket
import time
from datetime import datetime
from threading import Thread

import pytest
import uvicorn
from playwright.sync_api import expect, sync_playwright


@pytest.fixture(scope="module")
def server_url():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config("app.main:app", log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.05)
            assert server.started, "The application server did not start"
            yield url
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive(), "The application server did not stop"


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    page = browser.new_page(viewport={"width": 1440, "height": 960}, timezone_id="Europe/Berlin")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield page
    page.close()
    assert not errors, errors


def select_equipment(page, equipment_id):
    button = page.locator(f'button[data-equipment-id="{equipment_id}"]')
    button.click()
    expect(button).to_have_attribute("aria-pressed", "true")


def submit_booking(page, server_url, starts_at, ends_at, expected_status):
    page.get_by_label("Starts at").fill(starts_at)
    page.get_by_label("Ends at").fill(ends_at)
    with page.expect_response(
        lambda response: response.url == f"{server_url}/bookings" and response.request.method == "POST"
    ) as pending_response:
        page.get_by_role("button", name="Create booking").click()
    response = pending_response.value
    assert response.status == expected_status
    return response


def test_booking_ui(page, server_url, equipment_ids):
    equipment_id, other_id = equipment_ids
    page.goto(server_url)
    expect(page.get_by_role("heading", name="Equipment bookings")).to_be_visible()
    expect(page.locator("#time-zone")).to_have_text("Europe/Berlin")
    select_equipment(page, equipment_id)
    expect(page.locator("#history-message")).to_have_text("No bookings for this equipment yet.")

    start, end = "2030-01-01T11:00", "2030-01-01T12:00"
    response = submit_booking(page, server_url, start, end, 201)
    booking = response.json()
    assert booking["equipment_id"] == equipment_id
    assert datetime.fromisoformat(booking["starts_at"]) == datetime.fromisoformat("2030-01-01T10:00:00Z")
    assert datetime.fromisoformat(booking["ends_at"]) == datetime.fromisoformat("2030-01-01T11:00:00Z")
    expect(page.locator("#booking-notice")).to_have_text("Booking created successfully.")
    expect(page.locator("#booking-list .booking-row")).to_have_count(1)

    submit_booking(page, server_url, start, end, 409)
    expect(page.locator("#booking-notice")).to_contain_text("already booked")
    expect(page.locator("#booking-list .booking-row")).to_have_count(1)

    submit_booking(page, server_url, end, "2030-01-01T13:00", 201)
    expect(page.locator("#booking-list .booking-row")).to_have_count(2)

    select_equipment(page, other_id)
    expect(page.locator("#history-message")).to_have_text("No bookings for this equipment yet.")
    submit_booking(page, server_url, start, end, 201)
    expect(page.locator("#booking-list .booking-row")).to_have_count(1)

    select_equipment(page, equipment_id)
    rows = page.locator("#booking-list .booking-row")
    expect(rows).to_have_count(2)
    rows.first.get_by_role("button", name="Cancel booking", exact=False).click()
    expect(page.locator("#history-notice")).to_have_text("Booking cancelled successfully.")
    expect(rows.first.locator(".booking-status")).to_have_text("Cancelled")
    expect(rows.first.get_by_role("button", name="Cancel booking", exact=False)).to_have_count(0)

    submit_booking(page, server_url, start, end, 201)
    expect(rows).to_have_count(3)
    expect(page.locator(".booking-status").filter(has_text="Active")).to_have_count(2)

    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.locator("#booking-form")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_catalog_retry_and_booking_errors(page, server_url, equipment_ids):
    equipment_id, other_id = equipment_ids
    page.route(f"{server_url}/equipment", lambda route: route.fulfill(status=503, json={}), times=1)
    page.goto(server_url)
    expect(page.locator("#catalog-message")).to_contain_text("Could not load equipment")
    page.get_by_role("button", name="Reload catalog").click()
    select_equipment(page, equipment_id)

    page.route(
        f"{server_url}/equipment/{other_id}/bookings",
        lambda route: route.fulfill(status=503, json={}),
        times=1,
    )
    select_equipment(page, other_id)
    expect(page.locator("#history-message")).to_contain_text("Could not load bookings")
    page.get_by_role("button", name="Refresh").click()
    expect(page.locator("#history-message")).to_have_text("No bookings for this equipment yet.")

    page.get_by_label("Starts at").fill("2030-01-01T12:00")
    page.get_by_label("Ends at").fill("2030-01-01T11:00")
    page.get_by_role("button", name="Create booking").click()
    expect(page.locator("#booking-notice")).to_contain_text("end is later than the start")

    start, end = "2030-01-01T11:00", "2030-01-01T12:00"
    page.route(f"{server_url}/bookings", lambda route: route.fulfill(status=422, json={}), times=1)
    submit_booking(page, server_url, start, end, 422)
    expect(page.locator("#booking-notice")).to_contain_text("Check the booking dates")

    page.route(f"{server_url}/bookings", lambda route: route.fulfill(status=404, json={}), times=1)
    submit_booking(page, server_url, start, end, 404)
    expect(page.locator("#booking-notice")).to_contain_text("equipment is no longer available")


def test_empty_catalog(page, server_url):
    page.route(f"{server_url}/equipment", lambda route: route.fulfill(json=[]))
    page.goto(server_url)
    expect(page.locator("#catalog-message")).to_have_text("No equipment has been added yet.")
    expect(page.locator("#booking-workspace")).to_be_hidden()
