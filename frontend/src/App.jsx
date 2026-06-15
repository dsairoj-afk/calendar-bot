import { useState, useEffect, useRef } from "react";

const TIME_BLOCKS = [
  "06:45 - 10:45",
  "10:45 - 14:45",
  "14:45 - 18:45",
  "18:45 - 22:45",
  "22:45 - 02:45",
  "02:45 - 06:45"
];

function generateDates(start, end) {
  const dates = [];
  const current = new Date(start);
  const last = new Date(end);

  while (current <= last) {
    dates.push(new Date(current).toISOString().split("T")[0]);
    current.setDate(current.getDate() + 1);
  }
  return dates;
}

export default function App() {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [schedule, setSchedule] = useState({});
  const [logs, setLogs] = useState([]);
  const [isRunning, setIsRunning] = useState(false);

  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  const toggle = (date, i) => {
    if (isRunning) return;

    const cur = schedule[date] || [];
    const updated = cur.includes(i)
      ? cur.filter(x => x !== i)
      : cur.length >= 2
      ? cur
      : [...cur, i];

    setSchedule({ ...schedule, [date]: updated });
  };

  const run = async () => {
    if (!startDate || !endDate) return alert("Select range");

    setLogs(["Starting bot..."]);
    setIsRunning(true);

    await fetch("http://localhost:8000/schedule", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        dateRange: { start: startDate, end: endDate },
        selectedBlocks: schedule
      })
    });

    const es = new EventSource("http://localhost:8000/schedule/stream");

    es.onmessage = (e) => {
      setLogs(prev => [...prev, e.data]);
    };

    es.onerror = () => {
      es.close();
      setIsRunning(false);
    };
  };

  const dates = startDate && endDate ? generateDates(startDate, endDate) : [];

  return (
    <div style={{ padding: 30 }}>
      <h2>Scheduler</h2>

      <input type="date" onChange={e => setStartDate(e.target.value)} />
      <input type="date" onChange={e => setEndDate(e.target.value)} />

      {dates.map(date => (
        <div key={date} style={{ border: "1px solid #ccc", margin: 10 }}>
          <h4>{date}</h4>

          {TIME_BLOCKS.map((b, i) => (
            <button
              key={i}
              onClick={() => toggle(date, i)}
              style={{
                margin: 5,
                background: schedule[date]?.includes(i) ? "green" : "#eee"
              }}
            >
              {b}
            </button>
          ))}
        </div>
      ))}

      <button onClick={run} disabled={isRunning}>
        {isRunning ? "Running..." : "Generate Schedule"}
      </button>

      <div style={{ marginTop: 20, background: "#111", color: "#0f0", padding: 10 }}>
        {logs.map((l, i) => <div key={i}>{l}</div>)}
        <div ref={endRef} />
      </div>
    </div>
  );
}