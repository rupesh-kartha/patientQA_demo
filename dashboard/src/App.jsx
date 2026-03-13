import { useState } from "react";
import PatientSelector from "./components/PatientSelector";
import PatientSummary from "./components/PatientSummary";
import ClinicalChat from "./components/ClinicalChat";

export default function App() {
  const [selectedPatientId, setSelectedPatientId] = useState(null);

  return (
    <div className="h-screen flex flex-col">
      <header className="bg-white border-b px-6 py-3 flex items-center justify-between shrink-0">
        <div>
          <h1 className="text-xl font-bold text-blue-700">Care Team Dashboard</h1>
          <p className="text-xs text-gray-400">Patient Q&A Agent Demo</p>
        </div>
      </header>

      <div className="flex-1 flex overflow-hidden">
        {/* Left: Patient list */}
        <aside className="w-72 border-r p-3 overflow-hidden flex flex-col shrink-0">
          <PatientSelector
            onSelect={setSelectedPatientId}
            selectedId={selectedPatientId}
          />
        </aside>

        {/* Center: Patient summary */}
        <main className="flex-1 p-4 overflow-hidden">
          <PatientSummary patientId={selectedPatientId} />
        </main>

        {/* Right: Clinical chat sidebar */}
        <aside className="w-96 border-l p-3 overflow-hidden flex flex-col shrink-0">
          <ClinicalChat patientId={selectedPatientId} />
        </aside>
      </div>
    </div>
  );
}
