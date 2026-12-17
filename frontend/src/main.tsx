import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { completeOAuth } from "./auth";
import { ClientPortal } from "./components/ClientPortal";
import "./index.css";

const shareToken = /^\/share\/([\w-]+)\/?$/.exec(window.location.pathname)?.[1];

const root = ReactDOM.createRoot(document.getElementById("root")!);

// Finish any Google/GitHub redirect before the app loads saved work.
completeOAuth()
  .catch(() => "Sign-in did not complete. Please try again.")
  .then((authError) =>
    root.render(
      <React.StrictMode>
        {shareToken ? <ClientPortal token={shareToken} /> : <App authError={authError} />}
      </React.StrictMode>
    )
  );
