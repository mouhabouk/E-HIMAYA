import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { LESSON, NABEUL_AXIS, fakeCrisisApi } from "../../test/crisisFixtures";
import { fakeApi, renderApp } from "../../test/render";
import { AxisLessons } from "./AxisLessons";

describe("AxisLessons", () => {
  it("lists, adds, edits with a proof and drops with a reason", async () => {
    const crisis = fakeCrisisApi();
    const api = fakeApi(crisis);
    renderApp(<AxisLessons axis={NABEUL_AXIS} />, { api, lang: "ar" });
    expect(await screen.findByText(LESSON.text)).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "الدروس والتوصيات" })).toBeInTheDocument();

    const textBoxes = screen.getAllByLabelText("النص");
    fireEvent.change(textBoxes[textBoxes.length - 1] as HTMLElement, { target: { value: "التنسيق تأخر ساعتين" } });
    fireEvent.click(screen.getByRole("button", { name: "إضافة" }));
    await waitFor(() =>
      expect(crisis.addAxisLesson).toHaveBeenCalledWith(NABEUL_AXIS.id, {
        kind: "lesson",
        text: "التنسيق تأخر ساعتين",
        owner: null,
        due_on: null,
      }),
    );

    fireEvent.click(screen.getByRole("button", { name: "تعديل" }));
    fireEvent.click(screen.getByRole("radio", { name: "منجز" }));
    fireEvent.click(screen.getByRole("button", { name: "حفظ" }));
    expect(screen.getByText("الإنجاز يتطلب إثباتًا.")).toBeInTheDocument();
    expect(crisis.editAxisLesson).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("الإثبات"), { target: { value: "مذكرة 12" } });
    fireEvent.click(screen.getByRole("button", { name: "حفظ" }));
    await waitFor(() =>
      expect(crisis.editAxisLesson).toHaveBeenCalledWith(LESSON.id, expect.objectContaining({ status: "done", proof: "مذكرة 12" })),
    );

    vi.spyOn(window, "prompt").mockReturnValue("مكررة مع غيرها");
    fireEvent.click(await screen.findByRole("button", { name: "ترك" }));
    await waitFor(() => expect(crisis.dropAxisLesson).toHaveBeenCalledWith(LESSON.id, "مكررة مع غيرها"));
    // Deposit waits for the closing of the axis.
    expect(screen.queryByRole("button", { name: "إيداع في الذاكرة الوطنية" })).toBeNull();
  });

  it("deposits into the memory once the axis is closed", async () => {
    const crisis = fakeCrisisApi();
    renderApp(<AxisLessons axis={{ ...NABEUL_AXIS, status: "closed" }} />, { api: fakeApi(crisis), lang: "ar" });
    await screen.findByText(LESSON.text);
    fireEvent.click(screen.getByRole("button", { name: "إيداع في الذاكرة الوطنية" }));
    expect(await screen.findByText("أُودعت 1 عناصر في مسودة الذاكرة.")).toBeInTheDocument();
    expect(crisis.depositAxisLessons).toHaveBeenCalledWith(NABEUL_AXIS.id);
  });
});
