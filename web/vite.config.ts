import { defineConfig, type Plugin } from "vite";
import { rmSync } from "node:fs";
import { resolve } from "node:path";

/** GRID-derived outputs must never ship in a static build. */
function stripRealGridData(): Plugin {
  const realDir = resolve(__dirname, "dist/data/real");
  return {
    name: "strip-real-grid-data",
    closeBundle() {
      rmSync(realDir, { recursive: true, force: true });
    },
  };
}

export default defineConfig({
  plugins: [stripRealGridData()],
});
