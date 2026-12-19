"use client"

import { useState } from "react"

export default function AddRecipe() {
  const [stepText, setStepText] = useState("")
  const [steps, setSteps] = useState([
    { id: 1, text: "Wash and chop vegetables" },
    { id: 2, text: "Heat oil in pan" }
  ])
  const [ingredients, setIngredients] = useState([
    { id: 1, name: "Carrots", quantity: "" },
    { id: 2, name: "Dal", quantity: "" }
  ])
  const [videoPlaying, setVideoPlaying] = useState(false)
  const [transcriptVisible, setTranscriptVisible] = useState(false)
  const [transcript, setTranscript] = useState<{ time: string; text: string }[]>([])
  const [playbackSpeed, setPlaybackSpeed] = useState("1x")
  const [captions, setCaptions] = useState(false)

  return (
    <div className="flex flex-col min-h-screen bg-zinc-50 dark:bg-gray-900">
      <header className="border-b border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800">
        <div className="max-w-7xl mx-auto flex h-16 items-center justify-between px-6">
          <div className="flex items-center gap-3">
            <span className="text-xl font-bold">Andaaz-Se</span>
          </div>
          <div className="flex items-center gap-4">
            <a href="/" className="text-sm text-gray-700 dark:text-gray-300 hover:text-black">Back to Home</a>
          </div>
        </div>
      </header>

      <main className="flex-1 p-6">
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3 max-w-7xl mx-auto">

          {/* Left side: Video player */}
          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-medium text-gray-900 dark:text-gray-100">
                Recipe Video
              </h2>
              <div className="border rounded-lg dark:border-gray-700 overflow-hidden h-64">
                <img
                  className="w-full h-full object-cover"
                  src="/next.svg"
                  alt="Recipe video"
                  width={640}
                  height={360}
                />
              </div>
              <div className="mt-4 flex items-center gap-2 text-sm text-gray-600">
                <button className="flex items-center gap-1 px-3 py-1 rounded border border-gray-300 dark:border-gray-600">
                  ▶ Play
                </button>
                <span>0:00</span>
              </div>
              <div className="mt-4 flex items-center gap-2">
                <button className="px-3 py-1 rounded border border-gray-300 dark:border-gray-600 text-xs">
                  {playbackSpeed}
                </button>
                <button className="px-3 py-1 rounded border border-gray-300 dark:border-gray-600 text-xs ml-2">
                  {captions ? "CC" : "CC"}
                </button>
              </div>
            </div>

            <div>
              <h2 className="text-xl font-medium text-gray-900 dark:text-gray-100">
                Live Transcription
              </h2>
              {transcriptVisible ? (
                <div className="space-y-2 max-h-40 overflow-y-auto text-xs text-gray-600 dark:text-gray-400">
                  {transcript.map((seg, i) => (
                    <div key={i} className="flex gap-2">
                      <span className="w-16 text-mono">{seg.time}</span>
                      <span>{seg.text}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-gray-400 italic">Loading transcription...</p>
              )}
            </div>

            <div className="flex justify-end">
              <button
                onClick={() => setTranscriptVisible(!transcriptVisible)}
                className="px-4 py-2 bg-black text-white rounded hover:bg-gray-800 dark:hover:bg-gray-200 text-sm"
              >
                {transcriptVisible ? "Hide Transcript" : "Show Transcript"}
              </button>
            </div>
          </div>

          {/* Right side: Recipe details */}
          <div className="space-y-6">

            {/* Title and Star (top left and top right) */}
            <div className="p-4 border rounded-lg dark:border-gray-700">
              <div className="flex justify-between items-center">
                <input
                  type="text"
                  placeholder="Recipe title"
                  className="w-full border rounded py-2 px-3 focus:outline-none focus:ring-2 focus:ring-black dark:bg-gray-700 dark:text-white"
                />
                <svg
                  className="w-5 h-5 text-yellow-500"
                  viewBox="0 0 24 24"
                  fill="currentColor"
                >
                  <path d="M12 2c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2 2-1.9-2-2m5.66 2.33a.39.39 0 0 0 .12-.05L18.17 7.08a.39.39 0 0 0 .52-.24 3.99 3.99 0 0 0 .19-.81l-2.09-2.09a.39.39 0 0 0-.52-.36 5.969 5.969 0 0 0-1.66-.96l-3.11 1.45a.39.39 0 0 0-.06-.12L12 3.52l-4.17 2.17a.39.39 0 0 0-.06.12 5.964 5.964 0 0 0 .19.81l2.09 2.09a.39.39 0 0 0 .52.24 3.992 3.992 0 0 0 .52-.23l2.14-2.09Z"/>
                </svg>
              </div>
            </div>

            {/* Steps and Ingredients section */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {/* Steps (70%) */}
              <div>
                <h2 className="text-sm font-medium text-gray-600 dark:text-gray-400 uppercase tracking-wider mb-3">
                  Recipe Steps
                </h2>
                <div className="space-y-2 max-h-48 overflow-y-auto">
                  {steps.map((step) => (
                    <div
                      key={step.id}
                      className="p-3 border rounded dark:border-gray-600 bg-gray-50 dark:bg-gray-800"
                    >
                      <div className="flex items-start gap-2">
                        <span className="w-2 h-2 rounded-full bg-black flex-shrink-0 mt-1"/>
                        <span className="flex-1">{step.text}</span>
                      </div>
                    </div>
                  ))}
                  <button
                    onClick={() =>
                      setSteps((prev) => [
                        ...prev,
                        { id: prev.length + 1, text: "New step" }
                      ])
                    }
                    className="text-xs text-gray-400 hover:underline"
                  >
                    Add step
                  </button>
                </div>
              </div>

              {/* Ingredients (30%) */}
              <div>
                <h2 className="text-sm font-medium text-gray-600 dark:text-gray-400 uppercase tracking-wider mb-3">
                  Ingredients
                </h2>
                <div className="space-y-2 max-h-48 overflow-y-auto">
                  {ingredients.map((ing) => (
                    <div
                      key={ing.id}
                      className="p-3 border rounded dark:border-gray-600 bg-gray-50 dark:bg-gray-800"
                    >
                      <div className="flex items-center gap-2">
                        <input
                          type="text"
                          value={ing.name}
                          onChange={(e) =>
                            setIngredients(
                              ingredients.map((i) =>
                                i.id === ing.id ? { ...i, name: e.target.value } : i
                              )
                            )
                          }
                          className="flex-1 border rounded py-1 px-2 focus:outline-none focus:ring-2 focus:ring-black dark:bg-gray-700 dark:text-white"
                        />
                        <span>{ing.quantity ? `${ing.quantity}` : ""}</span>
                        <svg
                          className="w-4 h-4 text-gray-400"
                          viewBox="0 0 24 24"
                          fill="currentColor"
                        >
                          <path d="M12 2c1.1 0 2 .9 2 2s-.9 2-2 2-2-.9-2-2 2-.9 2-2m0-2C8.14 2 5 5.14 5 9.5S8.14 17 12 17s7-1.9 7-5.5S15.86 2 12 2Zm.997 8.586-4.95 4.95a1 1 0 0 1-1.414 0l-2.095-2.095a1 1 0 0 1 0-1.414l4.95-4.95a1 1 0 0 1 1.414 0l2.095 2.095Z"/>
                        </svg>
                      </div>
                    </div>
                  ))}
                  <button
                    onClick={() =>
                      setIngredients((prev) => [
                        ...prev,
                        { id: prev.length + 1, name: "", quantity: "" }
                      ])
                    }
                    className="text-xs text-gray-400 hover:underline"
                  >
                    Add ingredient
                  </button>
                </div>
              </div>
            </div>

            {/* Footbar: add timestamps and tick button */}
            <div className="p-4 border-t border-gray-200 dark:border-gray-700">
              <div className="flex items-center justify-between">
                <p className="text-sm text-gray-600 dark:text-gray-400">
                  Add timestamps to link video segments with recipe steps
                </p>
                <div className="flex items-center gap-2">
                  <button className="px-4 py-2 bg-black text-white rounded hover:bg-gray-800 dark:hover:bg-gray-200 text-sm">
                    Add timestamps
                  </button>
                  <button className="px-4 py-2 bg-gray-200 text-gray-700 rounded hover:bg-gray-300 dark:hover:bg-gray-600 text-sm">
                    ✓
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}