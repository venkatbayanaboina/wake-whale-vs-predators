import type { NextConfig } from "next";

// A plain static site: `npm run build` writes it to out/, ready for any host.
// BASE_PATH is the folder it is served from, such as /wake-whale-vs-predators.
const config: NextConfig = {
  output: "export",
  basePath: process.env.BASE_PATH || "",
  devIndicators: false,
  turbopack: { root: __dirname },
};

export default config;
