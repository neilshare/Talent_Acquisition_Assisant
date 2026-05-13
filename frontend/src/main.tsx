import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { MantineProvider, localStorageColorSchemeManager } from "@mantine/core";
import { Notifications } from "@mantine/notifications";
import App from "./App";
import { mantineTheme } from "./theme";
import "./i18n";
import "./theme/global.css";
import "@mantine/core/styles.css";
import "@mantine/notifications/styles.css";

const colorSchemeManager = localStorageColorSchemeManager({
  key: "mantine-color-scheme",
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <MantineProvider
        theme={mantineTheme}
        defaultColorScheme="light"
        colorSchemeManager={colorSchemeManager}
      >
        <Notifications />
        <App />
      </MantineProvider>
    </BrowserRouter>
  </React.StrictMode>
);
