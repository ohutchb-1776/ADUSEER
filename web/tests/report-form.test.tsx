// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
import ReportRequestForm from "@/components/ReportRequestForm";

afterEach(cleanup);

describe("homeowner CTA (AC-21, AC-29, AC-48)", () => {
  it("builder match is first, consent box unticked by default", async () => {
    render(<ReportRequestForm lotId="x" address="1 Test St" />);
    const buttons = screen.getAllByRole("button");
    expect(buttons[0].textContent).toBe("Get matched with a local builder");
    await userEvent.click(buttons[0]);
    expect((screen.getByRole("checkbox") as HTMLInputElement).checked).toBe(false);
  });
  it("condo lots get no order button", () => {
    render(<ReportRequestForm lotId="x" address="1 Test St" allowOrder={false} />);
    expect(screen.queryByRole("button", { name: "Get the full report" })).toBeNull();
  });
});
