import React from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { client } from "./client/client.gen";
import "./styles.css";

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL;

if (apiBaseUrl) {
  client.setConfig({ baseUrl: apiBaseUrl });
}

const rootElement = document.getElementById("root");

if (!rootElement) {
  throw new Error("Root element not found");
}

createRoot(rootElement).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
