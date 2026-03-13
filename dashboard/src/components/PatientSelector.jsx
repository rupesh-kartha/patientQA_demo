import { useEffect, useState } from "react";
import { fetchPatients } from "../api";

function parsePatientList(raw) {
  const lines = raw.split("\n");
  const patients = [];
  for (const line of lines) {
    const match = line.match(/^- ID:\s*(\S+)\s*\|\s*Name:\s*(.+?)\s*\|\s*DOB:\s*(.+?)\s*\|\s*Gender:\s*(.+)$/);
    if (match) {
      patients.push({ id: match[1], name: match[2].trim(), dob: match[3].trim(), gender: match[4].trim() });
    }
  }
  return patients;
}

export default function PatientSelector({ onSelect, selectedId }) {
  const [patients, setPatients] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchPatients()
      .then((data) => {
        setPatients(parsePatientList(data.raw || ""));
      })
      .catch(() => setPatients([]))
      .finally(() => setLoading(false));
  }, []);

  const filtered = patients.filter(
    (p) =>
      p.name.toLowerCase().includes(search.toLowerCase()) ||
      p.id.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="bg-white rounded-lg shadow p-4 h-full flex flex-col">
      <h2 className="text-lg font-semibold mb-3">Patients</h2>
      <input
        type="text"
        placeholder="Search by name or ID..."
        className="border rounded px-3 py-2 mb-3 text-sm w-full focus:outline-none focus:ring-2 focus:ring-blue-400"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      {loading ? (
        <p className="text-sm text-gray-500">Loading patients...</p>
      ) : (
        <ul className="overflow-y-auto flex-1 space-y-1">
          {filtered.map((p) => (
            <li key={p.id}>
              <button
                onClick={() => onSelect(p.id)}
                className={`w-full text-left px-3 py-2 rounded text-sm transition ${
                  selectedId === p.id
                    ? "bg-blue-600 text-white"
                    : "hover:bg-gray-100"
                }`}
              >
                <span className="font-medium">{p.name}</span>
                <span className="block text-xs opacity-70">
                  {p.gender} &middot; DOB {p.dob}
                </span>
              </button>
            </li>
          ))}
          {filtered.length === 0 && (
            <li className="text-sm text-gray-400 px-3">No patients found</li>
          )}
        </ul>
      )}
    </div>
  );
}
