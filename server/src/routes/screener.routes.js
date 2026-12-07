import express from "express";
import axios from "axios";
import auth from "../middleware/auth.js";

const router = express.Router();
const MARKET_SERVICE_URL = process.env.MARKET_SERVICE_URL || "http://127.0.0.1:8000";

router.get("/:symbol", auth, async (req, res) => {
  try {
    const { symbol } = req.params;

    const { data } = await axios.get(
      `${MARKET_SERVICE_URL}/screener/${symbol}`
    );

    const hasData = Boolean(
      data.sector ||
      (data.quarterly && data.quarterly.length > 0) ||
      (data.annual && data.annual.length > 0)
    );
    const quoteSummaryError = data.quoteSummary?.error;
    const providerError =
      data.error ||
      (typeof quoteSummaryError === "string"
        ? quoteSummaryError
        : quoteSummaryError?.description ||
          (quoteSummaryError ? JSON.stringify(quoteSummaryError) : null));

    if (providerError || !hasData) {
      const message =
        providerError || `Market service returned no screener data for ${symbol}.`;
      console.error(`[Screener] Market service failed for ${symbol}:`, message);
      return res.status(502).json({ msg: message });
    }

    res.json(data);
  } catch (err) {
    console.error(
      `[Screener] Request failed for ${req.params.symbol}:`,
      err.response?.data || err.message
    );
    res.status(502).json({ msg: "Screener market data request failed." });
  }
});


export default router;
