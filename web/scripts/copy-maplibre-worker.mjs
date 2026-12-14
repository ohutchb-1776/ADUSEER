// MapLibre loads its web worker from a URL next to its own bundle, which Next's bundler does not
// emit. Copy the self-contained worker into public/ so LotMap can point setWorkerUrl() at it.
import { copyFileSync, mkdirSync } from "node:fs";
mkdirSync("public/vendor", { recursive: true });
copyFileSync("node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs", "public/vendor/maplibre-gl-worker.mjs");
