/** @type {import('next').NextConfig} */
// Static export served by the web server at /apps/etd-compliance/ (no Node process on the server).
// The API is expected at <basePath>/api unless NEXT_PUBLIC_API_URL says otherwise.
const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "/apps/etd-compliance";
const nextConfig = {
  reactStrictMode: true,
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  basePath,
  env: { NEXT_PUBLIC_BASE_PATH: basePath },
};
export default nextConfig;
