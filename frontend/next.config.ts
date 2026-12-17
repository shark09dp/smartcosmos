import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Container (frontend/Dockerfile): servidor mínimo com só o que o app usa.
  output: "standalone",
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
