import type { IconName, Tone } from "../components/Icon";
import type { Category } from "./types";

/** Icon and tone of each category on the tiles of the room (intake form, call-taking cards; OS2). */
export const CATEGORY_TILE: Record<Category, [IconName, Tone]> = {
  medical: ["medicalServices", "red"],
  fire: ["localFireDepartment", "red"],
  traffic_accident: ["localShipping", "amber"],
  drowning: ["water", "teal"],
  flood: ["thunderstorm", "sky"],
  chemical_leak: ["science", "purple"],
  landslide: ["landslide", "amber"],
  sos: ["crisisAlert", "red"],
  earthquake: ["domainDisabled", "orange"],
  other: ["description", "slate"],
};

/** The order of the tiles: the most frequent calls first. */
export const TILE_ORDER = Object.keys(CATEGORY_TILE) as Category[];

/** 24×24 single-path pictograms (stroke-free fill), used in the list, the detail page and the map markers. */
export const CATEGORY_ICON_PATHS: Record<Category, string> = {
  // Bell with alert lines
  sos: "M12 2a1.5 1.5 0 0 1 1.5 1.5v.7A6.5 6.5 0 0 1 18.5 10.5V15l2 2.5V19h-17v-1.5l2-2.5v-4.5a6.5 6.5 0 0 1 5-6.3v-.7A1.5 1.5 0 0 1 12 2zm-2.5 18h5a2.5 2.5 0 0 1-5 0z",
  // Flame
  fire: "M12 2c1 3.5 5.5 5.5 5.5 11a5.5 5.5 0 0 1-11 0c0-2.6 1.3-4.2 2.4-5.4.2 1.6.9 2.7 2 3.2C10.3 8 11 4.8 12 2zm0 12.5c-1 1-1.8 1.8-1.8 3a1.8 1.8 0 0 0 3.6 0c0-1.2-.8-2-1.8-3z",
  // Waves
  flood:
    "M3 8.5c1.5 0 2.2-1.5 4.5-1.5S10.5 8.5 12 8.5s2.2-1.5 4.5-1.5S19.5 8.5 21 8.5V11c-1.5 0-2.2-1.5-4.5-1.5S13.5 11 12 11 9.8 9.5 7.5 9.5 4.5 11 3 11zm0 6c1.5 0 2.2-1.5 4.5-1.5s3 1.5 4.5 1.5 2.2-1.5 4.5-1.5 3 1.5 4.5 1.5V17c-1.5 0-2.2-1.5-4.5-1.5S13.5 17 12 17s-2.2-1.5-4.5-1.5S4.5 17 3 17z",
  // Car
  traffic_accident:
    "M6.5 5h11l2.5 6v7.5a1 1 0 0 1-1 1h-1.5a1 1 0 0 1-1-1V17H7.5v1.5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V11zm1.3 2-1.6 4h11.6l-1.6-4zM7 12.8a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zm10 0a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3z",
  // Lifebuoy
  drowning:
    "M12 2a10 10 0 1 1 0 20 10 10 0 0 1 0-20zm0 5a5 5 0 1 0 0 10 5 5 0 0 0 0-10zm-6.3-.9L4.2 7.6l3.1 3.1A5 5 0 0 1 8.5 9zm12.6 0-2.6 2.9a5 5 0 0 1 1.2 1.7l3.1-3.1zM8.5 15l-3.1 3.1 1.5 1.5 3-3.1A5 5 0 0 1 8.5 15zm7 0a5 5 0 0 1-1.4 1.5l3 3.1 1.5-1.5z",
  // Mountain with falling rocks
  landslide: "M2 20 9 7l4 6 2-3 7 10zm15-15a2 2 0 1 1 0 4 2 2 0 0 1 0-4zm3.5 4a1.3 1.3 0 1 1 0 2.6 1.3 1.3 0 0 1 0-2.6z",
  // Flask
  chemical_leak:
    "M9 2h6v2h-1v5.2l5.6 9.3A2 2 0 0 1 17.9 22H6.1a2 2 0 0 1-1.7-3.5L10 9.2V4H9zm-.8 13-2.1 3.5c-.1.2 0 .5.3.5h11.2c.3 0 .4-.3.3-.5L15.8 15z",
  // A building with a crack (report 16, ز1)
  earthquake:
    "M4 21V8l8-5 8 5v13h-6v-5l-2 3 1-5-3 3v4zm4-9v2h2v-2zm6 0v2h2v-2z",
  // Cross
  medical: "M9 3h6v6h6v6h-6v6H9v-6H3V9h6z",
  // Circle with dots
  other: "M12 2a10 10 0 1 1 0 20 10 10 0 0 1 0-20zM7 10.5a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zm5 0a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zm5 0a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3z",
};
