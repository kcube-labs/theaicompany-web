'use client';

import { useState } from 'react';
import { Brain, Send, X } from 'lucide-react';

interface ChatModalProps {
  isOpen: boolean;
  onClose: () => void;
}

interface Message {
  role: 'user' | 'assistant';
  content: string;
}

export default function ChatModal({ isOpen, onClose }: ChatModalProps) {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      content: "Hi! I'm your AI strategist. I'm trained on all of The AI Company's services, platform capabilities, and case studies. How can I help you?",
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSend = async () => {
    if (!input.trim() || loading) return;

    const userMessage: Message = { role: 'user', content: input };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setLoading(true);

    try {
      // Try to use RAG service if available
      const response = await fetch('/api/rag/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: input,
          collections: ['case_studies', 'services', 'faqs'],
          top_k: 6,
        }),
      });

      if (response.ok) {
        const data = await response.json();
        // Extract relevant information from RAG response
        let assistantResponse = 'Based on our knowledge base:\n\n';
        
        if (data.results) {
          const allResults: any[] = [];
          Object.values(data.results).forEach((collection: any) => {
            if (Array.isArray(collection)) {
              allResults.push(...collection);
            }
          });
          
          if (allResults.length > 0) {
            assistantResponse += allResults
              .slice(0, 3)
              .map((result: any, idx: number) => {
                const doc = result.document || result.content || '';
                return `${idx + 1}. ${doc.substring(0, 200)}...`;
              })
              .join('\n\n');
          } else {
            assistantResponse += "I couldn't find specific information about that. Would you like to schedule a call to discuss this further?";
          }
        } else {
          assistantResponse += "I couldn't find specific information about that. Would you like to schedule a call to discuss this further?";
        }

        setMessages((prev) => [...prev, { role: 'assistant', content: assistantResponse }]);
      } else {
        // Fallback response if RAG is unavailable
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: "I'm currently unable to access our knowledge base. Please feel free to call us directly for immediate assistance, or try asking a different question.",
          },
        ]);
      }
    } catch (error) {
      console.error('Chat error:', error);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: "I encountered an error. Please call us directly for assistance, or try again later.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-gray-900 bg-opacity-75 z-[100] flex items-end justify-end p-4 sm:p-8">
      <div className="bg-white w-full max-w-sm h-[80vh] sm:h-[60vh] rounded-xl flex flex-col shadow-2xl">
        <div className="p-4 border-b flex justify-between items-center bg-indigo-700 rounded-t-xl">
          <h5 className="text-lg font-bold text-white flex items-center">
            <Brain className="w-5 h-5 mr-2" /> AI Knowledge Base
          </h5>
          <button onClick={onClose} className="text-white hover:text-gray-200">
            <X className="w-6 h-6" />
          </button>
        </div>
        <div className="flex-grow p-4 overflow-y-auto text-sm space-y-3">
          {messages.map((msg, idx) => (
            <div
              key={idx}
              className={`p-3 rounded-lg ${
                msg.role === 'user'
                  ? 'bg-indigo-100 text-indigo-900 ml-auto max-w-[80%]'
                  : 'bg-gray-100 text-gray-800 mr-auto max-w-[80%]'
              }`}
            >
              {msg.content}
            </div>
          ))}
          {loading && (
            <div className="bg-gray-100 text-gray-800 p-3 rounded-lg mr-auto max-w-[80%]">
              Thinking...
            </div>
          )}
        </div>
        <div className="p-4 border-t">
          <div className="flex space-x-2">
            <input
              type="text"
              placeholder="Type your question..."
              className="flex-grow p-3 border border-gray-300 rounded-lg focus:ring-indigo-500 focus:border-indigo-500 text-sm"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && handleSend()}
              disabled={loading}
            />
            <button
              onClick={handleSend}
              disabled={loading || !input.trim()}
              className="p-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Send className="w-5 h-5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}


