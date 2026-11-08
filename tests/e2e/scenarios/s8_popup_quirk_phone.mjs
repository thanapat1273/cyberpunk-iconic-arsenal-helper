// Same as s7 on a phone: the popup docks at the bottom of the map and must still leave the pin visible.
import { quirkFlow } from "./s7_popup_quirk.mjs";
export const meta = { title: "Popup shows the iconic effect (phone)", viewport: { width: 390, height: 844, dpr: 3, mobile: true } };

export default async function (h) {
  const s = await quirkFlow(h, "Satori");
  h.check("popup is docked at the bottom", await h.page.eval(`document.querySelector("#mapPop").classList.contains("dock")`));
  h.check("no sideways page scroll", await h.page.eval(`document.documentElement.scrollWidth <= innerWidth`));
}
