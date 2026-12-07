import { useEffect, useState } from "react";
import api from "../services/api";

export default function MarketDataNotice() {
  const [mode, setMode] = useState(null);

  useEffect(() => {
    let active = true;

    api.get("/api/stocks/data-mode")
      .then(({ data }) => {
        if (active) setMode(data);
      })
      .catch(() => {
        if (active) setMode({ unavailable: true });
      });

    return () => {
      active = false;
    };
  }, []);

  if (!mode) return null;

  const isMock = mode.isMock === true;
  const message = mode.unavailable
    ? "Market data source could not be verified. Treat displayed market values as unverified."
    : isMock
      ? "DEMO DATA — Prices and financial metrics are synthetic, generated locally, and are not real market data. Do not use for investment decisions."
      : null;

  if (!message) return null;

  return (
    <aside
      role="status"
      style={{
        position: "sticky",
        top: 0,
        zIndex: 10000,
        padding: "10px 16px",
        background: isMock ? "#78350f" : "#7f1d1d",
        borderBottom: `1px solid ${isMock ? "#f59e0b" : "#ef4444"}`,
        color: "#fff7ed",
        textAlign: "center",
        fontSize: "13px",
        fontWeight: 600,
      }}
    >
      {message}
    </aside>
  );
}
