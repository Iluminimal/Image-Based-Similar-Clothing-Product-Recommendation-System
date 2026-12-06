import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { toast } from "sonner";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { signInAs } from "@/test/auth";
import { json, stubApi } from "@/test/api-mock";
import { makeAdminCategory, makeAdminProduct } from "@/test/fixtures";
import { renderWithQuery } from "@/test/render";
import { EditProductView, NewProductView } from "./product-views";

const push = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/admin/products/new",
}));
vi.mock("sonner", () => ({ toast: Object.assign(vi.fn(), { error: vi.fn(), success: vi.fn() }) }));
// jsdom-д object URL байдаггүй.
vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:preview", revokeObjectURL: () => {} }));

const categories = [
  makeAdminCategory({ id: 9, article_type: "Shirts" }),
  makeAdminCategory({ id: 10, article_type: "Jeans", sub_category: "Bottomwear", path: "apparel/bottomwear/jeans" }),
];
const photo = () => new File(["pixels"], "shirt.jpg", { type: "image/jpeg" });

beforeEach(() => {
  vi.mocked(toast.error).mockClear();
  vi.mocked(toast.success).mockClear();
  push.mockClear();
  signInAs("warehouse");
});
afterEach(() => vi.unstubAllGlobals());

async function fillRequired(price = "87900") {
  await userEvent.type(screen.getByLabelText("Name"), "Linen camp shirt");
  await userEvent.selectOptions(screen.getByLabelText("Category"), "9");
  await userEvent.type(screen.getByLabelText("Price (₮)"), price);
}

describe("NewProductView", () => {
  it("offers the categories grouped by their parents", async () => {
    stubApi({ "GET /api/v1/admin/categories": { body: categories } });
    renderWithQuery(<NewProductView />);

    const select = await screen.findByLabelText("Category");
    expect(within(select).getByRole("group", { name: "Apparel › Topwear" })).toBeInTheDocument();
    expect(within(select).getByRole("group", { name: "Apparel › Bottomwear" })).toBeInTheDocument();
  });

  it("does not create anything without a photo or with invalid details", async () => {
    const api = stubApi({ "GET /api/v1/admin/categories": { body: categories } });
    renderWithQuery(<NewProductView />);
    await screen.findByLabelText("Category");

    await userEvent.click(screen.getByRole("button", { name: "Create product" }));

    expect(await screen.findByText("Enter a name")).toBeInTheDocument();
    expect(screen.getByText("Choose a category")).toBeInTheDocument();
    expect(screen.getByText("Enter a price in whole tugrik, like 87900")).toBeInTheDocument();
    // Зураггүй байгааг бусадтай нь хамт мэдээлнэ, дараагийн оролдлогод биш.
    expect(screen.getByText("Choose a photo of the product.")).toBeInTheDocument();
    await fillRequired();
    await userEvent.click(screen.getByRole("button", { name: "Create product" }));
    expect(await screen.findByText("Choose a photo of the product.")).toBeInTheDocument();
    expect(api.calls.filter((c) => c.method === "POST")).toHaveLength(0);
  });

  it("rejects a photo of the wrong type before uploading", async () => {
    const api = stubApi({ "GET /api/v1/admin/categories": { body: categories } });
    renderWithQuery(<NewProductView />);
    await screen.findByLabelText("Category");

    // `accept` нь зөвхөн файл сонгогчийг шүүнэ; чирсэн эсвэл нэр нь солигдсон файл form-д хүрсээр
    // байна.
    await userEvent
      .setup({ applyAccept: false })
      .upload(screen.getByLabelText("Photo"), new File(["x"], "doc.pdf", { type: "application/pdf" }));

    expect(await screen.findByText("Use a JPEG, PNG or WebP photo.")).toBeInTheDocument();
    expect(screen.queryByAltText("Preview of the chosen photo")).not.toBeInTheDocument();
    expect(api.calls.filter((c) => c.method === "POST")).toHaveLength(0);
  });

  it("uploads the photo with the price in minor units and opens the new product", async () => {
    const created = makeAdminProduct({ id: 41 });
    const api = stubApi({
      "GET /api/v1/admin/categories": { body: categories },
      "POST /api/v1/admin/products": { body: created, status: 201 },
    });
    renderWithQuery(<NewProductView />);
    await screen.findByLabelText("Category");

    await userEvent.upload(screen.getByLabelText("Photo"), photo());
    expect(screen.getByAltText("Preview of the chosen photo")).toBeInTheDocument();
    await fillRequired("87900");
    await userEvent.type(screen.getByLabelText("Colour (optional)"), "Blue");
    await userEvent.click(screen.getByRole("button", { name: "Create product" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/admin/products/41"));
    const post = api.calls.find((c) => c.method === "POST")!;
    expect(post.headers.get("authorization")).toBe("Bearer t");
    expect(post.form?.get("file")).toBeInstanceOf(File);
    expect(Object.fromEntries([...post.form!.entries()].filter(([key]) => key !== "file"))).toEqual({
      name: "Linen camp shirt",
      category_id: "9",
      gender: "Women",
      base_colour: "Blue",
      price_cents: "8790000",
      stock_quantity: "0",
      is_active: "true",
    });
  });

  it("can create a product that is not on sale yet, and shows which photo was chosen", async () => {
    const api = stubApi({
      "GET /api/v1/admin/categories": { body: categories },
      "POST /api/v1/admin/products": { body: makeAdminProduct({ id: 42, is_active: false }), status: 201 },
    });
    renderWithQuery(<NewProductView />);
    await screen.findByLabelText("Category");
    expect(screen.getByText("No file")).toBeInTheDocument();
    await userEvent.upload(screen.getByLabelText("Photo"), photo());
    expect(screen.getByText("shirt.jpg")).toBeInTheDocument();
    await fillRequired();
    const onSale = screen.getByRole("switch", { name: "On sale" });
    expect(onSale).toBeChecked();

    await userEvent.click(onSale);
    await userEvent.click(screen.getByRole("button", { name: "Create product" }));

    await waitFor(() => expect(push).toHaveBeenCalled());
    expect(api.calls.find((c) => c.method === "POST")!.form?.get("is_active")).toBe("false");
  });

  it("keeps what was typed when the server refuses", async () => {
    stubApi({
      "GET /api/v1/admin/categories": { body: categories },
      "POST /api/v1/admin/products": json(
        { title: "Invalid image", status: 422, type: "urn:angel:problem:invalid-image" },
        422,
      ),
    });
    renderWithQuery(<NewProductView />);
    await screen.findByLabelText("Category");
    await userEvent.upload(screen.getByLabelText("Photo"), photo());
    await fillRequired();

    await userEvent.click(screen.getByRole("button", { name: "Create product" }));

    await waitFor(() => expect(screen.getByRole("button", { name: "Create product" })).toBeEnabled());
    expect(push).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Name")).toHaveValue("Linen camp shirt");
  });
});

const unusualPhoto = {
  title: "Unusual photo",
  status: 409,
  type: "urn:angel:problem:unusual-photo",
  similarity: 0.51,
  threshold: 0.728,
};

describe("a photo that looks unlike the catalogue", () => {
  async function submitNewProduct(handler: (confirmed: boolean) => Response) {
    const api = stubApi({
      "GET /api/v1/admin/categories": { body: categories },
      "POST /api/v1/admin/products": (call) => handler(call.form?.get("confirm_unusual_photo") === "true"),
    });
    renderWithQuery(<NewProductView />);
    await screen.findByLabelText("Category");
    await userEvent.upload(screen.getByLabelText("Photo"), photo());
    await fillRequired();
    await userEvent.click(screen.getByRole("button", { name: "Create product" }));
    return api;
  }
  const askThenCreate = (confirmed: boolean) =>
    confirmed ? json(makeAdminProduct({ id: 43 }), 201) : json(unusualPhoto, 409);

  it("asks first, without an error message, and creates the product once the worker confirms", async () => {
    const api = await submitNewProduct(askThenCreate);

    const dialog = await screen.findByRole("dialog", { name: "Check this photo" });
    expect(vi.mocked(toast.error)).not.toHaveBeenCalled();
    expect(push).not.toHaveBeenCalled();
    await userEvent.click(within(dialog).getByRole("button", { name: "It is correct, save it" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/admin/products/43"));
    const sent = api.calls.filter((c) => c.method === "POST");
    expect(sent.map((c) => c.form?.get("confirm_unusual_photo"))).toEqual([null, "true"]);
    expect(sent[1]!.form?.get("name")).toBe("Linen camp shirt");
  });

  it("sends nothing more and keeps what was typed when another photo is wanted", async () => {
    const api = await submitNewProduct(askThenCreate);

    const dialog = await screen.findByRole("dialog", { name: "Check this photo" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Choose another photo" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(api.count("POST /api/v1/admin/products")).toBe(1);
    expect(push).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Name")).toHaveValue("Linen camp shirt");
  });

  it("asks the same question when a photo is replaced", async () => {
    const product = makeAdminProduct({ id: 7 });
    const api = stubApi({
      "GET /api/v1/admin/categories": { body: categories },
      "GET /api/v1/admin/products/7": () => json(product),
      "PUT /api/v1/admin/products/7/image": (call) =>
        call.form?.get("confirm_unusual_photo") === "true" ? json(product) : json(unusualPhoto, 409),
    });
    renderWithQuery(<EditProductView id={7} />);
    await userEvent.upload(await screen.findByLabelText("New photo"), photo());

    await userEvent.click(screen.getByRole("button", { name: "Replace photo" }));
    const dialog = await screen.findByRole("dialog", { name: "Check this photo" });
    await userEvent.click(within(dialog).getByRole("button", { name: "It is correct, save it" }));

    await waitFor(() => expect(vi.mocked(toast.success)).toHaveBeenCalledWith("Photo replaced. Visual search now uses the new one."));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(api.count("PUT /api/v1/admin/products/7/image")).toBe(2);
    expect(vi.mocked(toast.error)).not.toHaveBeenCalled();
  });
});

describe("EditProductView", () => {
  const product = makeAdminProduct({ id: 7, price_cents: 8_790_000, base_colour: "Blue" });
  const routes = {
    "GET /api/v1/admin/categories": { body: categories },
    "GET /api/v1/admin/products/7": { body: product },
  };

  it("shows the product's current values", async () => {
    stubApi(routes);
    renderWithQuery(<EditProductView id={7} />);

    expect(await screen.findByLabelText("Name")).toHaveValue("Linen camp shirt");
    expect(screen.getByLabelText("Price (₮)")).toHaveValue("87900");
    expect(screen.getByLabelText("On the shelf")).toHaveValue("12");
    expect(screen.getByText("Available to sell: 12 · held for orders: 0")).toBeInTheDocument();
    expect(screen.getByLabelText("Category")).toHaveValue("9");
    expect(screen.getByText("On sale")).toBeInTheDocument();
  });

  it("sends only details in a PATCH, clearing emptied options with null", async () => {
    const api = stubApi({
      ...routes,
      "PATCH /api/v1/admin/products/7": { body: { ...product, price_cents: 2_500_000 } },
    });
    renderWithQuery(<EditProductView id={7} />);
    const price = await screen.findByLabelText("Price (₮)");

    await userEvent.clear(price);
    await userEvent.type(price, "25000");
    await userEvent.clear(screen.getByLabelText("Colour (optional)"));
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(api.count("PATCH /api/v1/admin/products/7")).toBe(1));
    expect(api.calls.find((c) => c.method === "PATCH")!.body).toEqual({
      name: "Linen camp shirt",
      category_id: 9,
      gender: "Women",
      base_colour: null,
      season: "Fall",
      usage: "Ethnic",
      year: 2012,
      price_cents: 2_500_000,
    });
  });

  it("sends the shelf count when it is changed, and not again with the next unrelated save", async () => {
    let current = makeAdminProduct({ id: 7, name: "Linen shirt", stock_quantity: 3, committed: 2, on_hand: 5 });
    const api = stubApi({
      "GET /api/v1/admin/categories": { body: categories },
      "GET /api/v1/admin/products/7": () => json(current),
      "PATCH /api/v1/admin/products/7": (call) => {
        const changes = call.body as { on_hand?: number; name: string };
        const onHand = changes.on_hand ?? current.on_hand;
        current = { ...current, name: changes.name, on_hand: onHand, stock_quantity: onHand - 2 };
        return json(current);
      },
    });
    renderWithQuery(<EditProductView id={7} />);
    const shelf = await screen.findByLabelText("On the shelf");
    expect(shelf).toHaveValue("5");

    await userEvent.clear(shelf);
    await userEvent.type(shelf, "9");
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
    expect(await screen.findByText("Available to sell: 7 · held for orders: 2")).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("Name"), " two");
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(api.count("PATCH /api/v1/admin/products/7")).toBe(2));

    const [first, second] = api.calls.filter((call) => call.method === "PATCH");
    expect(first!.body).toHaveProperty("on_hand", 9);
    expect(second!.body).not.toHaveProperty("on_hand");
  });

  it("replaces the photo through its own endpoint", async () => {
    const api = stubApi({
      ...routes,
      "PUT /api/v1/admin/products/7/image": { body: product },
    });
    renderWithQuery(<EditProductView id={7} />);
    await screen.findByLabelText("Name");

    await userEvent.click(screen.getByRole("button", { name: "Replace photo" }));
    expect(await screen.findByText("Choose a new photo first.")).toBeInTheDocument();
    await userEvent.upload(screen.getByLabelText("New photo"), photo());
    await userEvent.click(screen.getByRole("button", { name: "Replace photo" }));

    await waitFor(() => expect(api.count("PUT /api/v1/admin/products/7/image")).toBe(1));
    expect(api.calls.find((c) => c.method === "PUT")!.form?.get("file")).toBeInstanceOf(File);
  });

  it("puts price and stock right after the name, where they are edited most", async () => {
    stubApi(routes);
    renderWithQuery(<EditProductView id={7} />);
    await screen.findByLabelText("Name");

    const form = screen.getByRole("form", { name: "Product details" });
    expect(within(form).getAllByRole("heading").map((heading) => heading.textContent)).toEqual([
      "Basics",
      "Pricing and inventory",
      "Attributes",
    ]);
  });

  it("changes the status from the top of the page without losing what is being typed", async () => {
    const api = stubApi({
      ...routes,
      "POST /api/v1/admin/products/7/deactivate": { body: { ...product, is_active: false } },
    });
    renderWithQuery(<EditProductView id={7} />);
    const name = await screen.findByLabelText("Name");
    await userEvent.type(name, " two");
    expect(screen.getByText("Shown in the shop, search and similar items.")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("switch", { name: "Sell Linen camp shirt" }));

    await waitFor(() => expect(api.count("POST /api/v1/admin/products/7/deactivate")).toBe(1));
    expect(await screen.findByText(/^Not shown in the shop/)).toBeInTheDocument();
    expect(name).toHaveValue("Linen camp shirt two");
  });

  it("says there are unsaved changes only once something changed", async () => {
    stubApi(routes);
    renderWithQuery(<EditProductView id={7} />);
    const name = await screen.findByLabelText("Name");
    expect(screen.queryByText("Unsaved changes")).not.toBeInTheDocument();

    await userEvent.type(name, "x");

    expect(screen.getByText("Unsaved changes")).toBeInTheDocument();
  });

  it("goes back to the list as it was filtered, also after deleting", async () => {
    const api = stubApi({ ...routes, "DELETE /api/v1/admin/products/7": () => new Response(null, { status: 204 }) });
    renderWithQuery(<EditProductView id={7} from="?status=inactive&page=2" />);
    await screen.findByLabelText("Name");
    expect(screen.getByRole("link", { name: "All products" })).toHaveAttribute(
      "href",
      "/admin/products?status=inactive&page=2",
    );

    await userEvent.click(screen.getByRole("button", { name: "Delete product" }));
    const dialog = await screen.findByRole("dialog", { name: "Delete this product?" });
    expect(api.count("DELETE /api/v1/admin/products/7")).toBe(0);
    await userEvent.click(within(dialog).getByRole("button", { name: "Delete" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/admin/products?status=inactive&page=2"));
  });

  it.each(["https://evil.example", "//evil.example", "/account"])("ignores a way back that is not a list filter (%s)", async (from) => {
    stubApi(routes);
    renderWithQuery(<EditProductView id={7} from={from} />);

    expect(await screen.findByRole("link", { name: "All products" })).toHaveAttribute("href", "/admin/products");
  });

  it("shows an administrator the product read-only, with no way to save, withdraw or replace the photo", async () => {
    signInAs("admin");
    stubApi(routes);
    renderWithQuery(<EditProductView id={7} />);

    expect(await screen.findByLabelText("Name")).toBeDisabled();
    expect(screen.getByText("Warehouse staff change products. You can only view them.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save changes" })).not.toBeInTheDocument();
    expect(screen.queryByRole("switch")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Delete product" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Replace photo" })).not.toBeInTheDocument();
  });

  it("says when the product does not exist", async () => {
    stubApi({
      "GET /api/v1/admin/categories": { body: categories },
      "GET /api/v1/admin/products/7": json({ title: "Product not found", status: 404 }, 404),
    });
    renderWithQuery(<EditProductView id={7} />);

    expect(await screen.findByText("There is no such product.")).toBeInTheDocument();
  });
});

describe("EditProductView, when the product changes elsewhere", () => {
  it("keeps what is being typed and refreshes the fields that were not touched", async () => {
    let product = makeAdminProduct({ id: 7, name: "Linen shirt", stock_quantity: 5, on_hand: 5, updated_at: "2026-10-01T10:00:00Z" });
    stubApi({
      "GET /api/v1/admin/categories": { body: categories },
      "GET /api/v1/admin/products/7": () => json(product),
    });
    const { client } = renderWithQuery(<EditProductView id={7} />);
    const name = await screen.findByLabelText("Name");
    await userEvent.clear(name);
    await userEvent.type(name, "Linen camp shirt");

    // Үлдэгдлийг өөр панель эсвэл tab-аас өөрчлөхөд барааг дахин татна.
    product = { ...product, stock_quantity: 9, on_hand: 9, updated_at: "2026-10-02T10:00:00Z" };
    await client.invalidateQueries();

    await waitFor(() => expect(screen.getByLabelText("On the shelf")).toHaveValue("9"));
    expect(screen.getByLabelText("Name")).toHaveValue("Linen camp shirt");
  });
});

describe("EditProductView, when the product changes while the shelf count is being typed", () => {
  it("still sends the count that was typed", async () => {
    let current = makeAdminProduct({ id: 7, name: "Linen shirt", stock_quantity: 5, committed: 0, on_hand: 5, updated_at: "2026-10-01T10:00:00Z" });
    const api = stubApi({
      "GET /api/v1/admin/categories": { body: categories },
      "GET /api/v1/admin/products/7": () => json(current),
      "PATCH /api/v1/admin/products/7": () => json(current),
    });
    const { client } = renderWithQuery(<EditProductView id={7} />);
    const shelf = await screen.findByLabelText("On the shelf");
    await userEvent.clear(shelf);
    await userEvent.type(shelf, "9");

    // Энэ хооронд захиалга орж, бараа дахин татагдана.
    current = { ...current, stock_quantity: 4, committed: 1, updated_at: "2026-10-02T10:00:00Z" };
    await client.invalidateQueries();
    expect(await screen.findByText("Available to sell: 4 · held for orders: 1")).toBeInTheDocument();
    expect(shelf).toHaveValue("9");
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(api.count("PATCH /api/v1/admin/products/7")).toBe(1));
    expect(api.calls.find((call) => call.method === "PATCH")!.body).toHaveProperty("on_hand", 9);
  });
});
