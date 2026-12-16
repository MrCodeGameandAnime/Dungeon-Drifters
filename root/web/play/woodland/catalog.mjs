import catalog from "./catalog.json" with {type:"json"};

export {catalog};
export const artUrl = path => new URL("../assets/woodland/" +
  path.split("/").map(encodeURIComponent).join("/"), import.meta.url).href;
