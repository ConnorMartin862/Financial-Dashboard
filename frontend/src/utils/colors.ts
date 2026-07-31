// A curated, cohesive palette for categorical data (pie slices, chart
// series) — deliberately not the default rainbow a charting library
// picks on its own, kept in the same tonal family as the app's teal
// accent so category charts still feel like part of one design system.

export const CATEGORY_COLORS: string[] = [
  "#0F6E5D", // teal (app accent)
  "#C97B5D", // warm clay
  "#4C7EA8", // dusty blue
  "#C9A227", // muted gold
  "#8B6BA0", // soft plum
  "#7A9B76", // sage
  "#B5563C", // rust
  "#6B7280", // slate
  "#B87D8B", // soft rose
];

export function colorForIndex(index: number): string {
  return CATEGORY_COLORS[index % CATEGORY_COLORS.length];
}