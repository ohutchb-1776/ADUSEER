import type { NextConfig } from "next";

// Server code reads engine output from public/data at request time (lib/data.ts). Only these files are
// traced into the server functions, so a Vercel deploy does not ship the whole repo. Plan PDFs are included
// because the lot page checks that a PDF exists before linking it (the PDF itself is served from the CDN).
const LOT_DATA = ["./public/data/*.json", "./public/data/lots/**/*.json", "./lot-data/**/*.gz"];

const nextConfig: NextConfig = {
  reactStrictMode: true,
  outputFileTracingIncludes: {
    // Keys are globs over route paths, so "[lotId]" must not be written literally (brackets are a glob class).
    "/lot/**": [...LOT_DATA, "./public/data/plans/**/*.pdf"],
    "/builders": LOT_DATA,
    "/api/address-index": ["./public/data/*.json"],
    "/api/lot/**": LOT_DATA,
  },
};

export default nextConfig;
