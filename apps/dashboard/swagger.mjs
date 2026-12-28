// Keep Swagger usable during a demo without a CDN.
import { mkdir, copyFile } from "node:fs/promises";
await mkdir("dist/swagger", { recursive: true });
for (const file of [
  "swagger-ui.css",
  "swagger-ui-bundle.js",
  "LICENSE",
  "NOTICE",
  "swagger-ui-bundle.js.LICENSE.txt",
]) {
  await copyFile(
    "node_modules/swagger-ui-dist/" + file,
    "dist/swagger/" + file,
  );
}
