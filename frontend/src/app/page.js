"use client";

import { useState, useRef, useEffect } from "react";

export default function Home() {
  const [messages, setMessages] = useState([
    { role: "bot", content: "Hello! Upload a file (PDF, CSV, Excel, JSON, or TXT) and I'll help you analyze it." }
  ]);
  const [input, setInput] = useState("");
  const [fileUrl, setFileUrl] = useState(null);
  const [currentPage, setCurrentPage] = useState(null);
  const [showPdfViewer, setShowPdfViewer] = useState(false);
  const fileInputRef = useRef(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [uploadedFileName, setUploadedFileName] = useState(null);
  const [isWebSearchEnabled, setIsWebSearchEnabled] = useState(true);
  const messagesEndRef = useRef(null);
  const streamRef = useRef(null);
  const audioContextRef = useRef(null);

  // Auto-scroll when messages update
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Cleanup audio when unmounting
  useEffect(() => {
    return () => {
      if (streamRef.current) streamRef.current.getTracks().forEach(track => track.stop());
      if (audioContextRef.current) audioContextRef.current.close();
    };
  }, []);

  // 🧩 Helper: File type icon
  const getFileIcon = (fileName) => {
    if (!fileName) return "📁";
    const ext = fileName.split(".").pop().toLowerCase();
    if (ext === "pdf") return "📄";
    if (ext === "csv" || ext === "xlsx" || ext === "xls") return "📊";
    if (ext === "json") return "🧾";
    if (ext === "txt") return "🗒";
    return "📁";
  };

  // 📤 Handle File Upload
  const handleFileChange = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    const fileUrl = URL.createObjectURL(file);
    setFileUrl(fileUrl);
    setUploadedFileName(file.name);

    const formData = new FormData();
    formData.append("file", file);

    setMessages(prev => [...prev, { role: "bot", content: `Uploading ${getFileIcon(file.name)} "${file.name}"...` }]);

    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/upload`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) throw new Error("File upload failed");

      const result = await response.json();
      const successMessage = { role: "bot", content: result.message };
      setMessages(prev => [...prev.slice(0, -1), successMessage]);
    } catch (error) {
      console.error("Upload error:", error);
      setMessages(prev => [
        ...prev.slice(0, -1),
        { role: "bot", content: "❌ Error uploading the file. Make sure backend is running at http://127.0.0.1:8000" }
      ]);
    }
  };

  // 💬 Handle Chat Send
  const handleSend = async () => {
    if (!input.trim()) return;

    const userMessage = { role: "user", content: input };
    setMessages(prev => [...prev, userMessage]);
    setInput("");
    setIsStreaming(true);

    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: input, search_web: isWebSearchEnabled }),
      });

      if (!response.ok) throw new Error("Network response was not ok");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      const botMessageIndex = messages.length + 1;
      let botMessageData = {
        role: "bot",
        content: "",
        isStreaming: true,
        citations: [],
        used_vlm: false,
        vlm_pages: [],
        response_type: null,
      };

      setMessages(prev => [...prev, botMessageData]);

      let accumulatedContent = "";
      let buffer = "";
      let firstCitationSet = false;

      while (true) {
        const { value, done } = await reader.read();
        if (done) {
          setIsStreaming(false);
          setMessages(prev =>
            prev.map((msg, idx) =>
              idx === botMessageIndex ? { ...msg, isStreaming: false } : msg
            )
          );
          break;
        }

        const chunk = decoder.decode(value, { stream: true });
        buffer += chunk;
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const data = line.slice(6);
            if (data === "[DONE]") continue;

            try {
              const parsed = JSON.parse(data);

              if (parsed.type === "metadata") {
                botMessageData = {
                  ...botMessageData,
                  citations: parsed.citations || [],
                  used_vlm: parsed.used_vlm || false,
                  vlm_pages: parsed.vlm_pages || [],
                  response_type: parsed.response_type,
                };

                setMessages(prev => {
                  const newMessages = [...prev];
                  newMessages[botMessageIndex] = botMessageData;
                  return newMessages;
                });

                // 👇 No auto split unless user chooses via button
                if (
                  uploadedFileName?.toLowerCase().endsWith(".pdf") &&
                  !firstCitationSet &&
                  parsed.citations?.length > 0
                ) {
                  firstCitationSet = true;
                  setCurrentPage(parsed.citations[0]);
                }

              } else if (parsed.type === "content") {
                accumulatedContent += parsed.content;
                botMessageData.content = accumulatedContent;

                setMessages(prev => {
                  const newMessages = [...prev];
                  newMessages[botMessageIndex] = { ...botMessageData };
                  return newMessages;
                });
              }
            } catch (e) {
              console.error("Parse error:", e);
            }
          }
        }
      }
    } catch (error) {
      console.error("Fetch error:", error);
      setIsStreaming(false);
      setMessages(prev => [
        ...prev,
        {
          role: "bot",
          content:
            "❌ Failed to connect to the backend. Make sure it's running on http://127.0.0.1:8000.",
        },
      ]);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !isStreaming) handleSend();
  };

  return (
    <div className="flex h-screen bg-gray-50">
      {/* LEFT SIDE: Chat Section */}
      <div className={`flex flex-col transition-all duration-300 ${showPdfViewer ? "w-1/2" : "w-full"}`}>
        {/* Header */}
        <header className="p-4 border-b bg-white shadow-sm flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-gray-800">MultiModal Document Chatbot</h1>
            {uploadedFileName && (
              <p className="text-sm text-gray-600 mt-1">
                Uploaded: {getFileIcon(uploadedFileName)}{" "}
                <span className="font-medium">{uploadedFileName}</span>
              </p>
            )}
            <p className="text-xs text-gray-400 mt-1">
              Supported: PDF, Excel, CSV, JSON, TXT
            </p>
          </div>

          {/* 👇 Toggle PDF Viewer */}
          {uploadedFileName?.toLowerCase().endsWith(".pdf") && (
            <button
              onClick={() => setShowPdfViewer(!showPdfViewer)}
              className="text-sm text-blue-600 underline hover:text-blue-800 transition"
            >
              {showPdfViewer ? "Hide Document" : "Show Document"}
            </button>
          )}
        </header>

        {/* Chat Messages */}
        <main className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.map((msg, index) => (
            <div key={index} className={`flex items-start gap-3 ${msg.role === "user" ? "justify-end" : ""}`}>
              {msg.role === "bot" && (
                <div className="w-8 h-8 rounded-full bg-blue-500 flex items-center justify-center text-white font-bold">
                  V
                </div>
              )}
              <div className={`flex flex-col gap-2 max-w-[70%] ${msg.role === "user" ? "items-end" : "items-start"}`}>
                <div
                  className={`p-3 rounded-lg ${
                    msg.role === "user"
                      ? "bg-blue-500 text-white"
                      : "bg-gray-200 text-gray-800"
                  }`}
                >
                  <p className="whitespace-pre-wrap">
                    {msg.content}
                    {msg.isStreaming && (
                      <span className="inline-block w-2 h-4 ml-1 bg-blue-500 animate-pulse"></span>
                    )}
                  </p>
                </div>
              </div>
              {msg.role === "user" && (
                <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center text-white font-bold">
                  U
                </div>
              )}
            </div>
          ))}
          <div ref={messagesEndRef} />
        </main>

        {/* Footer */}
        <footer className="p-4 border-t bg-white shadow-lg">
          <div className="flex items-center gap-3">
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileChange}
              className="hidden"
              accept=".pdf,.csv,.xlsx,.xls,.json,.txt"
            />
            <button
              onClick={() => fileInputRef.current.click()}
              disabled={isStreaming}
              className="px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors"
            >
              Upload
            </button>

            <input
              type="text"
              placeholder={isStreaming ? "Generating response..." : "Type your message..."}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isStreaming}
              className="flex-1 p-2 border rounded-lg focus:ring-2 focus:ring-blue-500 text-black"
            />

            <button
              onClick={handleSend}
              disabled={isStreaming || !input.trim()}
              className="px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors"
            >
              {isStreaming ? "Sending..." : "Send"}
            </button>
          </div>
        </footer>
      </div>

      {/* RIGHT SIDE: Optional PDF Viewer */}
      {showPdfViewer && uploadedFileName?.toLowerCase().endsWith(".pdf") && (
        <div className="w-1/2 border-l bg-gray-100 flex flex-col">
          <iframe
            src={fileUrl}
            title="PDF Viewer"
            className="w-full h-full border-none"
          ></iframe>
        </div>
      )}
    </div>
  );
}
