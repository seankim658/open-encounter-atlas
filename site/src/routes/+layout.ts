// The site has no server, and the published files change every night
// without a rebuild, so every page renders in the browser. The static
// build's fallback page answers every address the host has no file for.
export const ssr = false;
export const prerender = false;
