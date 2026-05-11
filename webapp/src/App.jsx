import { useEffect, useState } from "react";
import { Routes, Route } from "react-router-dom";
import BottomNav from "./components/BottomNav";
import Ratings from "./pages/Ratings";
import AddGame from "./pages/AddGame";
import History from "./pages/History";

function getChatId() {
  // 1. From Telegram WebApp initDataUnsafe.chat
  try {
    const tg = window.Telegram?.WebApp;
    if (tg) {
      tg.ready();
      tg.expand();
      const chat = tg.initDataUnsafe?.chat;
      if (chat?.id) return String(chat.id);
    }
  } catch (_) {}

  // 2. From URL query param ?chat_id=...
  const params = new URLSearchParams(window.location.search);
  const qp = params.get("chat_id");
  if (qp) return qp;

  return null;
}

export default function App() {
  const [chatId, setChatId] = useState(null);

  useEffect(() => {
    setChatId(getChatId());
  }, []);

  return (
    <>
      <Routes>
        <Route path="/" element={<Ratings chatId={chatId} />} />
        <Route path="/add" element={<AddGame chatId={chatId} />} />
        <Route path="/history" element={<History chatId={chatId} />} />
      </Routes>
      <BottomNav />
    </>
  );
}
