import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { ClientPortal } from "./components/ClientPortal";
import "./index.css";

const shareToken = /^\/share\/([\w-]+)\/?$/.exec(window.location.pathname)?.[1];

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    {shareToken ? <ClientPortal token={shareToken} /> : <App />}
  </React.StrictMode>
);
