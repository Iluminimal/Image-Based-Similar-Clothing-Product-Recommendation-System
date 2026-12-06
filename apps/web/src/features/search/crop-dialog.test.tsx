import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { INITIAL_BOX } from "./crop-box";
import { CropDialog } from "./crop-dialog";
import { cropPhoto } from "./crop-photo";

vi.mock("./crop-photo", () => ({ cropPhoto: vi.fn() }));
const crop = vi.mocked(cropPhoto);
const cropped = new File(["part"], "photo.jpg", { type: "image/jpeg" });
const photo = new File(["whole"], "photo.jpg", { type: "image/jpeg" });

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => "blob:crop");
  URL.revokeObjectURL = vi.fn();
  crop.mockReset();
  crop.mockResolvedValue(cropped);
});

function open() {
  const onCrop = vi.fn();
  const onOpenChange = vi.fn();
  const view = render(<CropDialog open onOpenChange={onOpenChange} photo={photo} onCrop={onCrop} />);
  return { onCrop, onOpenChange, view };
}
const area = () => screen.getByRole("group", { name: /Crop frame/ });
const apply = () => userEvent.click(screen.getByRole("button", { name: "Crop and search" }));
const sentBox = () => crop.mock.calls[0]![1];

describe("CropDialog", () => {
  it("shows the photo with a frame and four corners", () => {
    open();

    expect(screen.getByRole("img", { name: "Photo to crop" })).toHaveAttribute("src", "blob:crop");
    expect(screen.getAllByRole("button", { name: /corner$/ })).toHaveLength(4);
    expect(screen.getByRole("status")).toHaveTextContent("Selected: 84% wide, 84% tall");
  });

  it("hands back the cropped photo and the frame, then closes", async () => {
    const { onCrop, onOpenChange } = open();

    await apply();

    await waitFor(() => expect(onCrop).toHaveBeenCalledWith(cropped, INITIAL_BOX));
    expect(crop).toHaveBeenCalledWith(photo, INITIAL_BOX);
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });

  it("moves the frame and resizes it from the keyboard, in bigger steps with Shift", async () => {
    open();

    fireEvent.keyDown(area(), { key: "ArrowRight" });
    fireEvent.keyDown(screen.getByRole("button", { name: "Bottom right corner" }), { key: "ArrowUp", shiftKey: true });
    await apply();

    await waitFor(() => expect(crop).toHaveBeenCalled());
    expect(sentBox().x).toBeCloseTo(INITIAL_BOX.x + 0.02);
    expect(sentBox().width).toBeCloseTo(INITIAL_BOX.width);
    expect(sentBox().height).toBeCloseTo(INITIAL_BOX.height - 0.1);
    expect(screen.getByRole("status")).toHaveTextContent("Selected: 84% wide, 74% tall");
  });

  it("follows a pointer that drags a corner, measured against the photo", async () => {
    open();
    const stage = area().parentElement!;
    stage.getBoundingClientRect = () => ({ left: 0, top: 0, width: 200, height: 400, right: 200, bottom: 400, x: 0, y: 0, toJSON() {} });
    const corner = screen.getByRole("button", { name: "Top left corner" });

    fireEvent.pointerDown(corner, { clientX: 10, clientY: 10, pointerId: 1 });
    fireEvent.pointerMove(corner, { clientX: 50, clientY: 90, pointerId: 1 });
    fireEvent.pointerUp(corner, { pointerId: 1 });
    fireEvent.pointerMove(corner, { clientX: 150, clientY: 300, pointerId: 1 }); // тавьсны дараа дагахгүй
    await apply();

    await waitFor(() => expect(crop).toHaveBeenCalled());
    // 200 px өргөнд 40 px = 0.2; 400 px өндөрт 80 px = 0.2.
    expect(sentBox().x).toBeCloseTo(INITIAL_BOX.x + 0.2);
    expect(sentBox().y).toBeCloseTo(INITIAL_BOX.y + 0.2);
    expect(sentBox().width).toBeCloseTo(INITIAL_BOX.width - 0.2);
  });

  it("stays open and says so when the browser cannot crop", async () => {
    crop.mockRejectedValueOnce(new Error("no canvas"));
    const { onCrop, onOpenChange } = open();

    await apply();

    expect(await screen.findByRole("alert")).toHaveTextContent("could not be cropped");
    expect(onCrop).not.toHaveBeenCalled();
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it("does nothing when cancelled, and releases the preview when it goes away", async () => {
    const { onCrop, onOpenChange, view } = open();

    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    view.unmount();

    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(onCrop).not.toHaveBeenCalled();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:crop");
  });
});
