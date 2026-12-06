import { useState, useRef, useEffect, useCallback } from "react";
import {
  Box, Card, CardContent, Typography, TextField, Stack,
  Chip, Alert, Avatar, IconButton, Tooltip,
  CircularProgress, Divider, List, ListItemButton, ListItemText,
  Dialog, DialogTitle, DialogContent, DialogActions, Button,
  useMediaQuery, useTheme, Select, MenuItem, FormControl,
} from "@mui/material";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import SmartToyIcon from "@mui/icons-material/SmartToy";
import PersonIcon from "@mui/icons-material/Person";
import SendIcon from "@mui/icons-material/Send";
import StopIcon from "@mui/icons-material/Stop";
import AddIcon from "@mui/icons-material/Add";
import MicIcon from "@mui/icons-material/Mic";
import CloseIcon from "@mui/icons-material/Close";
import UploadFileIcon from "@mui/icons-material/UploadFile";
import MenuIcon from "@mui/icons-material/Menu";
import EditIcon from "@mui/icons-material/Edit";
import DeleteIcon from "@mui/icons-material/Delete";
import AddCommentIcon from "@mui/icons-material/AddComment";
import RecordVoiceOverIcon from "@mui/icons-material/RecordVoiceOver";
import {
  askAssistant, analyzeFile, assistantEnhanced, transcribeAudio,
  analyzeOralPitch,
  listConversations, getConversation, renameConversation, deleteConversation,
  addConversationMessage, getAIModels, AIConversation,
} from "../api/ai";
import { pollTaskResult } from "../utils/asyncTask";

interface Message {
  role: "user" | "assistant";
  content: string;
  source?: string;
  fileName?: string;
}

interface UploadedFile {
  name: string;
  size: number;
  type: string;
  file: File;
}

const WELCOME_MESSAGE: Message = {
  role: "assistant",
  content: "Bonjour ! Je suis votre Assistant IA. Je peux vous aider à :\n\n• Préparer votre soutenance (questions, structure, timing)\n• Analyser vos documents (PDF, Word, Excel, Images)\n• Transcrire vos fichiers audio\n• Répondre à vos questions sur la méthodologie\n• Vous donner des conseils pour le jury\n• Dicter vos questions à l'oral\n\nPosez votre question, uploadez un document/audio, ou utilisez le micro pour commencer.",
  source: "welcome",
};

export default function UnifiedAiAssistant() {
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down("md"));

  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [messages, setMessages] = useState<Message[]>([WELCOME_MESSAGE]);
  const [uploadedFile, setUploadedFile] = useState<UploadedFile | null>(null);
  const [extractedText, setExtractedText] = useState<string>("");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [speechRecognition, setSpeechRecognition] = useState<any>(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const bottomRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<any>(null);

  // --- Historique des conversations ---
  const [conversations, setConversations] = useState<AIConversation[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [loadingConversations, setLoadingConversations] = useState(true);
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  const [renameTarget, setRenameTarget] = useState<AIConversation | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [openingId, setOpeningId] = useState<number | null>(null);

  // --- Coach oral : analyse du discours ---
  const [oralOpen, setOralOpen] = useState(false);
  const [oralText, setOralText] = useState("");
  const [oralMinutes, setOralMinutes] = useState(15);
  const [oralTitle, setOralTitle] = useState("");
  const [oralLoading, setOralLoading] = useState(false);

  // --- Choix du modèle IA ---
  const [selectedModel, setSelectedModel] = useState<string>("auto");
  const [aiModels, setAiModels] = useState<{ id: string; label: string }[]>([]);

  const fetchConversations = useCallback(async () => {
    try {
      const res = await listConversations();
      setConversations(res.data);
    } catch {
      // silencieux : l'historique ne bloque pas le chat
    } finally {
      setLoadingConversations(false);
    }
  }, []);

  useEffect(() => {
    fetchConversations();
    getAIModels()
      .then((res) => setAiModels(res.data.models || []))
      .catch(() => setAiModels([]));
  }, [fetchConversations]);

  useEffect(() => {
    // Initialiser la reconnaissance vocale
    if (typeof window !== 'undefined' && ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)) {
      const SpeechRecognition = (window as any).webkitSpeechRecognition || (window as any).SpeechRecognition;
      const recognition = new SpeechRecognition();
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = 'fr-FR';

      recognition.onresult = (event: any) => {
        let finalTranscript = '';
        for (let i = event.resultIndex; i < event.results.length; ++i) {
          if (event.results[i].isFinal) {
            finalTranscript += event.results[i][0].transcript;
          }
        }
        if (finalTranscript) {
          setInput(prev => prev + ' ' + finalTranscript);
        }
      };

      recognition.onerror = (event: any) => {
        console.error('Speech recognition error:', event.error);
        setError('Erreur de reconnaissance vocale. Veuillez réessayer.');
        setIsRecording(false);
      };

      recognition.onend = () => {
        setIsRecording(false);
      };

      recognitionRef.current = recognition;
      setSpeechRecognition(recognition);
    }
  }, []);

  const scrollToBottom = () => {
    setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
  };

  // Scroll automatique vers le dernier message à chaque nouveau message
  useEffect(() => {
    const t = setTimeout(() => {
      bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }, 50);
    return () => clearTimeout(t);
  }, [messages.length]);

  // ---------- Gestion des conversations ----------
  const startNewChat = () => {
    setActiveId(null);
    setMessages([WELCOME_MESSAGE]);
    setInput("");
    setError("");
    setUploadedFile(null);
    setExtractedText("");
    setMobileDrawerOpen(false);
  };

  const openConversation = async (id: number) => {
    setOpeningId(id);
    try {
      const res = await getConversation(id);
      const rawMessages = res.data?.messages;
      if (!Array.isArray(rawMessages)) {
        throw new Error("Format de réponse inattendu");
      }
      const msgs: Message[] = rawMessages.map((m: any) => ({
        role: m.role === "user" ? "user" : "assistant",
        content: m.content || "",
        source: m.source || undefined,
      }));
      setMessages(msgs.length ? msgs : [WELCOME_MESSAGE]);
      setActiveId(id);
      setError("");
      setUploadedFile(null);
      setExtractedText("");
    } catch (e: any) {
      console.error("Erreur chargement conversation", id, e?.response?.status, e?.response?.data || e);
      setError(e?.response?.status === 401
        ? "Session expirée. Reconnectez-vous."
        : "Impossible de charger cette conversation. Réessayez.");
    } finally {
      setOpeningId(null);
    }
    setMobileDrawerOpen(false);
    scrollToBottom();
  };

  const persistMessage = async (role: "user" | "assistant", content: string, source?: string) => {
    if (!activeId) return;
    try {
      await addConversationMessage(activeId, { role, content, source });
    } catch {
      // non bloquant
    }
  };

  const handleRename = async () => {
    if (!renameTarget || !renameValue.trim()) return;
    try {
      await renameConversation(renameTarget.id, renameValue.trim());
      setConversations(prev => prev.map(c => c.id === renameTarget.id ? { ...c, title: renameValue.trim() } : c));
    } catch {
      setError("Impossible de renommer la conversation.");
    }
    setRenameTarget(null);
    setRenameValue("");
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm("Supprimer définitivement cette conversation ?")) return;
    try {
      await deleteConversation(id);
      setConversations(prev => prev.filter(c => c.id !== id));
      if (activeId === id) startNewChat();
    } catch {
      setError("Impossible de supprimer la conversation.");
    }
  };

  const formatDate = (iso: string | null) => {
    if (!iso) return "";
    const d = new Date(iso);
    const today = new Date();
    const sameDay = d.toDateString() === today.toDateString();
    return sameDay
      ? d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })
      : d.toLocaleDateString("fr-FR", { day: "2-digit", month: "short" });
  };

  // ---------- Upload / vocal (fonctionnalités existantes conservées) ----------
  // Polling d'une tâche de fond (analyse fichier / transcription audio)
  const pollTask = async (taskId: string): Promise<any> =>
    pollTaskResult(taskId, { timeoutMs: 240000 });

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      const allowedTypes = [
        'application/pdf',
        'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'application/vnd.ms-excel',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'image/jpeg',
        'image/png',
        'image/gif',
        'audio/wav',
        'audio/mp3',
        'audio/m4a',
        'audio/ogg',
        'audio/webm'
      ];

      const isAudioFile = file.type.startsWith('audio/');

      if (allowedTypes.includes(file.type)) {
        setUploadedFile({
          name: file.name,
          size: file.size,
          type: file.type,
          file: file
        });
        setError("");

        setIsAnalyzing(true);
        try {
          let data: any;

          if (isAudioFile) {
            const response = await transcribeAudio(file);
            // Tâche de fond : on poll jusqu'au résultat (ou réponse synchrone si ancien backend)
            data = response.data?.task_id ? await pollTask(response.data.task_id) : response.data;
            if (data?.success) {
              setExtractedText(data.transcription);
              const content = `J'ai transcrit l'audio "${file.name}":\n\n"${data.transcription}"\n\nVous pouvez maintenant poser vos questions sur ce contenu.`;
              setMessages((prev) => [...prev, { role: "assistant", content, source: "audio_transcription" }]);
              persistMessage("assistant", content, "audio_transcription");
            } else {
              setError(data?.error || data?.alternative || "Erreur lors de la transcription audio");
            }
          } else {
            const response = await analyzeFile(file);
            data = response.data?.task_id ? await pollTask(response.data.task_id) : response.data;
            if (data?.success) {
              setExtractedText(data.extracted_text);
              const content = `J'ai analysé le fichier "${file.name}". Voici un aperçu:\n\n${data.extracted_text.substring(0, 500)}...\n\nVous pouvez maintenant poser vos questions sur ce document.`;
              setMessages((prev) => [...prev, { role: "assistant", content, source: "file_analysis" }]);
              persistMessage("assistant", content, "file_analysis");
            } else {
              setError(data?.error || "Erreur lors de l'analyse du fichier");
            }
          }
        } catch (err: any) {
          setError(err?.message || err?.response?.data?.error || "Erreur lors de l'analyse du fichier");
        } finally {
          setIsAnalyzing(false);
        }
      } else {
        setError("Type de fichier non supporté. Utilisez PDF, Word, Excel, images ou audio.");
      }
    }
  };

  const removeFile = () => {
    setUploadedFile(null);
    setExtractedText("");
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const startRecording = () => {
    if (recognitionRef.current && !isRecording) {
      try {
        recognitionRef.current.start();
        setIsRecording(true);
        setError("");
      } catch (err) {
        setError("Impossible de démarrer l'enregistrement vocal.");
      }
    }
  };

  const stopRecording = () => {
    if (recognitionRef.current && isRecording) {
      recognitionRef.current.stop();
      setIsRecording(false);
    }
  };

  const handleSend = async () => {
    const question = input.trim();
    if (!question && !uploadedFile) return;
    if (loading) return;

    const userMsg: Message = {
      role: "user",
      content: question || `Analyse du fichier: ${uploadedFile?.name}`,
      fileName: uploadedFile?.name
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);
    setError("");
    scrollToBottom();

    try {
      let response;
      const convId = activeId ?? undefined;

      // Si un document a été analysé, utiliser l'assistant amélioré avec le texte extrait
      const chosenModel = selectedModel === "auto" ? undefined : selectedModel;
      if (extractedText && extractedText.length > 0) {
        response = await assistantEnhanced({
          question: question || "Analyse ce document et donne-moi un résumé",
          document_text: extractedText,
          conversation_id: convId,
          model: chosenModel,
        });
      } else {
        response = await askAssistant({ question, conversation_id: convId, model: chosenModel });
      }

      // Réponse synchrone (ancien backend) ou tâche de fond → polling
      const data = response.data?.task_id
        ? await pollTaskResult(response.data.task_id, { timeoutMs: 150000 })
        : response.data;
      // La conversation est créée/retrouvée côté serveur : synchroniser l'ID actif
      if (data.conversation_id && data.conversation_id !== activeId) {
        setActiveId(data.conversation_id);
        fetchConversations();
      } else if (data.conversation_title) {
        fetchConversations();
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer || "Je n'ai pas pu générer de réponse.",
          source: data.source,
        },
      ]);
    } catch (e: any) {
      setError(e?.response?.data?.error || "Erreur lors de la communication avec l'assistant.");
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "Désolé, je rencontre un problème technique. Réessayez dans un instant ou contactez l'administration.",
          source: "error",
        },
      ]);
    } finally {
      setLoading(false);
      setUploadedFile(null);
      setExtractedText("");
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      scrollToBottom();
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // ---------- Coach oral : analyse du discours ----------
  const formatOralResult = (data: any): string => {
    const a = data?.coach_analysis || {};
    const parts: string[] = [];
    parts.push(`Analyse de votre discours (${a.total_words ?? 0} mots, ~${a.estimated_minutes ?? '?'} min prévues sur ${a.allocated_minutes ?? oralMinutes} min) :`);
    parts.push(`\nRythme : ${a.timing_feedback || 'N/A'}`);
    const sc = a.structure_checks || {};
    parts.push(`Structure : introduction ${sc.introduction_presente ? 'OK' : 'manquante'} · technique ${sc.aspects_techniques_presents ? 'OK' : 'à renforcer'} · conclusion ${sc.conclusion_presente ? 'OK' : 'manquante'}`);
    if (a.recommendations?.length) {
      parts.push('\nRecommandations :');
      a.recommendations.forEach((r: string) => parts.push(`• ${r}`));
    }
    if (data?.flashcards?.length) {
      parts.push('\nFiches mémo :');
      data.flashcards.forEach((f: any) => parts.push(`• ${f.slide_phase} — ${f.key_focus} : ${f.advice}`));
    }
    if (data?.anti_trap_tips?.length) {
      parts.push('\nQuestions pièges du jury :');
      data.anti_trap_tips.forEach((t: any) =>
        parts.push(`• ${t.trap_question}\n  Risque : ${t.trap_risk}\n  Bonne réponse : ${t.golden_response}`)
      );
    }
    return parts.join('\n');
  };

  const handleOralAnalysis = async () => {
    if (!oralText.trim() || oralLoading) return;
    setOralLoading(true);
    setError("");
    try {
      const res = await analyzeOralPitch({
        speech_text: oralText.trim(),
        allocated_minutes: oralMinutes,
        title: oralTitle.trim() || undefined,
      });
      const data = res.data?.task_id
        ? await pollTaskResult(res.data.task_id, { timeoutMs: 120000 })
        : res.data;
      setMessages((prev) => [
        ...prev,
        { role: "user", content: `Analyse de mon discours oral (${oralText.trim().split(/\s+/).length} mots, ${oralMinutes} min)` },
        { role: "assistant", content: formatOralResult(data), source: "oral-coach" },
      ]);
      setOralOpen(false);
      setOralText("");
      scrollToBottom();
    } catch (e: any) {
      setError(e?.response?.data?.error || "Erreur lors de l'analyse du discours.");
    } finally {
      setOralLoading(false);
    }
  };

  // ---------- Sidebar ----------
  const sidebarContent = (
    <Box sx={{ display: "flex", flexDirection: "column", height: "100%", bgcolor: "#f7f7f8" }}>
      {/* En-tête sidebar */}
      <Box sx={{ p: 2, display: "flex", alignItems: "center", gap: 1 }}>
        <Avatar sx={{ width: 32, height: 32, bgcolor: "primary.main" }}>
          <SmartToyIcon fontSize="small" />
        </Avatar>
        <Typography variant="subtitle1" fontWeight="bold" sx={{ flex: 1 }}>
          Assistant IA
        </Typography>
        {isMobile && (
          <IconButton size="small" onClick={() => setMobileDrawerOpen(false)}>
            <CloseIcon fontSize="small" />
          </IconButton>
        )}
      </Box>

      {/* Bouton New Chat */}
      <Box sx={{ px: 2, pb: 1 }}>
        <Button
          fullWidth
          variant="outlined"
          startIcon={<AddCommentIcon />}
          onClick={startNewChat}
          sx={{
            justifyContent: "flex-start",
            borderRadius: 2,
            textTransform: "none",
            borderColor: "divider",
            color: "text.primary",
            "&:hover": { borderColor: "primary.main", bgcolor: "action.hover" },
          }}
        >
          + New Chat
        </Button>
      </Box>

      <Divider sx={{ mx: 2 }} />

      {/* Liste des conversations */}
      <Box sx={{ flex: 1, overflowY: "auto", px: 1, py: 1 }}>
        {loadingConversations ? (
          <Box sx={{ display: "flex", justifyContent: "center", py: 3 }}>
            <CircularProgress size={20} />
          </Box>
        ) : conversations.length === 0 ? (
          <Typography variant="caption" color="text.secondary" sx={{ display: "block", px: 1.5, py: 2 }}>
            Aucune conversation. Commencez par envoyer un message.
          </Typography>
        ) : (
          <List dense disablePadding>
            {conversations.map((c) => (
              <ListItemButton
                key={c.id}
                selected={activeId === c.id}
                onClick={() => openConversation(c.id)}
                sx={{
                  borderRadius: 1.5,
                  mb: 0.5,
                  color: "text.primary",
                  "&:hover": { bgcolor: "grey.200" },
                  "&.Mui-selected": { bgcolor: "primary.main", color: "primary.contrastText", "&:hover": { bgcolor: "primary.dark" } },
                  "&.Mui-selected .conv-meta": { color: "rgba(255,255,255,0.75)" },
                  "&.Mui-selected .conv-actions .MuiIconButton-root": { color: "rgba(255,255,255,0.85)" },
                  "&:hover .conv-actions": { opacity: 1 },
                }}
              >
                <ListItemText
                  primary={c.title}
                  secondary={`${formatDate(c.updated_at)}${c.message_count ? ` · ${c.message_count} msg` : ""}`}
                  primaryTypographyProps={{
                    variant: "body2",
                    noWrap: true,
                    fontWeight: activeId === c.id ? 600 : 400,
                    color: "inherit",
                  }}
                  secondaryTypographyProps={{ variant: "caption", className: "conv-meta", color: "text.secondary" }}
                />
                {openingId === c.id ? (
                  <CircularProgress size={16} />
                ) : (
                <Box className="conv-actions" sx={{ display: "flex", opacity: 0, transition: "opacity 0.15s" }}>
                  <Tooltip title="Renommer">
                    <IconButton
                      size="small"
                      onClick={(e) => { e.stopPropagation(); setRenameTarget(c); setRenameValue(c.title); }}
                      sx={{ color: activeId === c.id ? "inherit" : "text.secondary" }}
                    >
                      <EditIcon sx={{ fontSize: 16 }} />
                    </IconButton>
                  </Tooltip>
                  <Tooltip title="Supprimer">
                    <IconButton
                      size="small"
                      onClick={(e) => { e.stopPropagation(); handleDelete(c.id); }}
                      sx={{ color: activeId === c.id ? "inherit" : "text.secondary" }}
                    >
                      <DeleteIcon sx={{ fontSize: 16 }} />
                    </IconButton>
                  </Tooltip>
                </Box>
                )}
              </ListItemButton>
            ))}
          </List>
        )}
      </Box>
    </Box>
  );

  return (
    <Box sx={{ display: "flex", height: "calc(100vh - 128px)", minHeight: 0 }}>
      {/* Sidebar desktop */}
      {!isMobile && (
        <Box
          sx={{
            width: sidebarOpen ? 280 : 0,
            flexShrink: 0,
            borderRight: "1px solid #e5e7eb",
            height: "100%",
            overflow: "hidden",
            transition: "width 0.3s ease",
          }}
        >
          {sidebarContent}
        </Box>
      )}

      {/* Sidebar mobile (drawer) */}
      {isMobile && (
        <Dialog open={mobileDrawerOpen} onClose={() => setMobileDrawerOpen(false)} maxWidth="xs" fullWidth>
          <DialogContent sx={{ p: 0, height: "70vh" }}>{sidebarContent}</DialogContent>
        </Dialog>
      )}

      {/* Zone principale */}
      <Box sx={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0, height: "100%", minHeight: 0, p: isMobile ? 1 : 2 }}>
        {isMobile && (
          <IconButton onClick={() => setMobileDrawerOpen(true)} sx={{ alignSelf: "flex-start", mb: 1, flexShrink: 0 }}>
            <MenuIcon />
          </IconButton>
        )}

        {/* En-tête compact : icône 40px, titre 20px, description 13px */}
        <Box sx={{ display: "flex", alignItems: "center", gap: 1.5, mb: 1, flexShrink: 0 }}>
          {!isMobile && (
            <IconButton
              onClick={() => setSidebarOpen(!sidebarOpen)}
              sx={{ flexShrink: 0 }}
              title={sidebarOpen ? "Masquer l'historique" : "Afficher l'historique"}
            >
              <MenuIcon />
            </IconButton>
          )}
          <Box
            sx={{
              width: 40,
              height: 40,
              borderRadius: 2,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              bgcolor: "primary.main",
              color: "primary.contrastText",
              flexShrink: 0,
            }}
          >
            <AutoAwesomeIcon fontSize="small" />
          </Box>
          <Box sx={{ minWidth: 0 }}>
            <Typography sx={{ fontSize: "1.25rem", fontWeight: 700, lineHeight: 1.2 }}>
              Assistant IA
            </Typography>
            <Typography sx={{ fontSize: "0.8125rem", color: "text.secondary", lineHeight: 1.3 }}>
              Posez vos questions, uploadez des documents, ou dictez à l'oral. Vos conversations sont sauvegardées.
            </Typography>
          </Box>
        </Box>

        {error && <Alert severity="error" sx={{ mb: 1, flexShrink: 0 }}>{error}</Alert>}

        <Card sx={{
          borderRadius: 3,
          border: '1px solid #e5e7eb',
          boxShadow: '0 1px 3px rgba(0,0,0,0.1)',
          overflow: 'hidden',
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          minHeight: 0,
        }}>
          <CardContent sx={{ p: 0, display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, height: '100%', '&:last-child': { pb: 0 } }}>
            {/* Messages Area : seule zone qui défile */}
            <Box
              sx={{
                flex: 1,
                minHeight: 0,
                overflowY: "auto",
                p: 3,
                display: "flex",
                flexDirection: "column",
                gap: 2,
              }}
            >
              {messages.map((m, i) => (
                <Box
                  key={i}
                  sx={{
                    display: "flex",
                    gap: 1.5,
                    justifyContent: m.role === "user" ? "flex-end" : "flex-start",
                    alignItems: "flex-start",
                  }}
                >
                  {m.role === "assistant" && (
                    <Avatar sx={{ width: 36, height: 36, bgcolor: "primary.main" }}>
                      <SmartToyIcon fontSize="small" />
                    </Avatar>
                  )}
                  <Box
                    sx={{
                      maxWidth: "75%",
                      px: 2.5,
                      py: 1.5,
                      borderRadius: 3,
                      bgcolor: m.role === "user" ? "primary.main" : "grey.50",
                      color: m.role === "user" ? "primary.contrastText" : "text.primary",
                      whiteSpace: "pre-wrap",
                      overflowWrap: "break-word",
                      wordBreak: "break-word",
                      border: m.role === "assistant" ? '1px solid #e5e7eb' : 'none',
                      boxShadow: m.role === "assistant" ? '0 1px 2px rgba(0,0,0,0.05)' : 'none',
                    }}
                  >
                    {m.fileName && (
                      <Chip
                        icon={<UploadFileIcon />}
                        label={m.fileName}
                        size="small"
                        sx={{ mb: 1, mr: 1 }}
                      />
                    )}
                    <Typography variant="body2" sx={{ lineHeight: 1.6 }}>
                      {m.content}
                    </Typography>
                    {m.source === "local" && (
                      <Chip label="Mode hors-ligne" size="small" sx={{ mt: 1, height: 20 }} />
                    )}
                    {m.source && m.source.startsWith("gemini-") && (
                      <Chip
                        label={m.source.replace("gemini-", "Gemini ").replace("-flash", " Flash").replace("-lite", " Lite")}
                        size="small"
                        variant="outlined"
                        sx={{ mt: 1, ml: 1, height: 20 }}
                      />
                    )}
                  </Box>
                  {m.role === "user" && (
                    <Avatar sx={{ width: 36, height: 36, bgcolor: "grey.400" }}>
                      <PersonIcon fontSize="small" />
                    </Avatar>
                  )}
                </Box>
              ))}
              {loading && (
                <Box sx={{ display: "flex", gap: 1.5 }}>
                  <Avatar sx={{ width: 36, height: 36, bgcolor: "primary.main" }}>
                    <SmartToyIcon fontSize="small" />
                  </Avatar>
                  <Box sx={{ px: 2.5, py: 1.5, borderRadius: 3, bgcolor: "grey.50", border: '1px solid #e5e7eb' }}>
                    <Stack direction="row" spacing={1} alignItems="center">
                      <CircularProgress size={16} />
                      <Typography variant="body2" color="text.secondary">
                        L'assistant réfléchit...
                      </Typography>
                    </Stack>
                  </Box>
                </Box>
              )}
              <div ref={bottomRef} />
            </Box>

            {/* Input Area : normal */}
            <Box sx={{ borderTop: '1px solid #e5e7eb', p: 2, bgcolor: 'background.paper', flexShrink: 0 }}>
              <Box
                sx={{
                  border: '1px solid #e5e7eb',
                  borderRadius: '20px',
                  bgcolor: 'background.paper',
                  boxShadow: '0 2px 10px rgba(0,0,0,0.05)',
                  px: 1.5,
                  pt: 0.5,
                  pb: 1,
                  transition: 'border-color 0.2s ease, box-shadow 0.2s ease',
                  '&:focus-within': {
                    borderColor: 'primary.main',
                    boxShadow: '0 0 0 3px rgba(25,118,210,0.12)',
                  },
                }}
              >
                {/* Uploaded File Display */}
                {(uploadedFile || isAnalyzing) && (
                  <Box sx={{ mb: 1, mt: 1, p: 1, bgcolor: 'grey.50', borderRadius: 2, border: '1px solid #e5e7eb' }}>
                    <Stack direction="row" spacing={1} alignItems="center" justifyContent="space-between">
                      <Stack direction="row" spacing={1} alignItems="center">
                        {isAnalyzing ? (
                          <>
                            <CircularProgress size={16} />
                            <Typography variant="body2" color="text.secondary">
                              Analyse du fichier en cours...
                            </Typography>
                          </>
                        ) : (
                          <>
                            <UploadFileIcon fontSize="small" color="action" />
                            <Typography variant="body2" sx={{ maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                              {uploadedFile?.name}
                            </Typography>
                            <Typography variant="caption" color="text.secondary">
                              ({uploadedFile ? (uploadedFile.size / 1024).toFixed(1) : 0} KB)
                            </Typography>
                          </>
                        )}
                      </Stack>
                      {!isAnalyzing && uploadedFile && (
                        <IconButton size="small" onClick={removeFile}>
                          <CloseIcon fontSize="small" />
                        </IconButton>
                      )}
                    </Stack>
                  </Box>
                )}

                {/* Text Input : en haut du conteneur, sans bordure propre */}
                <TextField
                  fullWidth
                  multiline
                  maxRows={6}
                  variant="standard"
                  placeholder="Posez votre question à l'IA..."
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  disabled={loading || isAnalyzing}
                  InputProps={{ disableUnderline: true }}
                  sx={{
                    '& .MuiInputBase-input': {
                      py: 1,
                      fontSize: '0.95rem',
                    },
                    '& .MuiInputBase-input::placeholder': {
                      color: 'text.secondary',
                      opacity: 0.8,
                    },
                  }}
                />

                {/* Toolbar : en bas du conteneur */}
                <Stack direction="row" spacing={1} alignItems="center" justifyContent="space-between">
                  {/* Left: "+" ajouter fichier/audio */}
                  <Stack direction="row" spacing={1} alignItems="center">
                    <input
                      type="file"
                      ref={fileInputRef}
                      onChange={handleFileUpload}
                      accept=".pdf,.doc,.docx,.xls,.xlsx,.jpg,.jpeg,.png,.gif,.wav,.mp3,.m4a,.ogg,.webm"
                      style={{ display: 'none' }}
                    />
                    <Tooltip title="Ajouter un fichier ou un audio (PDF, Word, Excel, Image, Audio)">
                      <IconButton
                        onClick={() => fileInputRef.current?.click()}
                        disabled={loading || isAnalyzing}
                        sx={{
                          color: 'text.secondary',
                          borderRadius: '50%',
                          width: 36,
                          height: 36,
                          '&:hover': { bgcolor: 'grey.100' },
                        }}
                      >
                        {isAnalyzing ? <CircularProgress size={18} /> : <AddIcon />}
                      </IconButton>
                    </Tooltip>
                    <Tooltip title="Analyser mon discours oral (rythme, structure, questions pièges)">
                      <IconButton
                        onClick={() => setOralOpen(true)}
                        disabled={loading || isAnalyzing}
                        sx={{
                          color: 'text.secondary',
                          borderRadius: '50%',
                          width: 36,
                          height: 36,
                          '&:hover': { bgcolor: 'grey.100' },
                        }}
                      >
                        <RecordVoiceOverIcon fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </Stack>

                  {/* Right: Modèle IA (texte simple) + micro + envoyer */}
                  <Stack direction="row" spacing={0.5} alignItems="center">
                    <FormControl variant="standard" size="small" sx={{ minWidth: 0 }}>
                      <Select
                        value={selectedModel}
                        onChange={(e) => setSelectedModel(e.target.value)}
                        disabled={loading || isAnalyzing}
                        disableUnderline
                        variant="standard"
                        renderValue={(v) => {
                          const found = aiModels.find((m) => m.id === v);
                          const short = v === "auto"
                            ? "Auto"
                            : (found?.label || v).replace("Gemini ", "").replace(" Flash Lite", " Lite").replace(" Flash", "");
                          return (
                            <Typography variant="caption" color="text.secondary" noWrap>
                              {short}
                            </Typography>
                          );
                        }}
                        sx={{
                          fontSize: '0.8rem',
                          '& .MuiSelect-select': { py: 0.5, pr: '18px !important' },
                          '& .MuiSelect-icon': { right: 0, fontSize: 18 },
                        }}
                      >
                        <MenuItem value="auto">
                          <Typography variant="body2">Auto (recommandé)</Typography>
                        </MenuItem>
                        {aiModels.map((m) => (
                          <MenuItem key={m.id} value={m.id}>
                            <Typography variant="body2">{m.label}</Typography>
                          </MenuItem>
                        ))}
                      </Select>
                    </FormControl>

                    {/* Voice Recording */}
                    {speechRecognition ? (
                      <Tooltip title={isRecording ? "Arrêter l'enregistrement" : "Dicter à l'oral"}>
                        <IconButton
                          onClick={isRecording ? stopRecording : startRecording}
                          disabled={loading || isAnalyzing}
                          sx={{
                            color: isRecording ? 'error.main' : 'text.secondary',
                            borderRadius: '50%',
                            width: 36,
                            height: 36,
                            '&:hover': { bgcolor: 'grey.100' },
                          }}
                        >
                          {isRecording ? <StopIcon fontSize="small" /> : <MicIcon fontSize="small" />}
                        </IconButton>
                      </Tooltip>
                    ) : (
                      <Tooltip title="Reconnaissance vocale non supportée">
                        <span>
                          <IconButton
                            disabled
                            sx={{
                              color: 'text.secondary',
                              borderRadius: '50%',
                              width: 36,
                              height: 36,
                              opacity: 0.4,
                            }}
                          >
                            <MicIcon fontSize="small" />
                          </IconButton>
                        </span>
                      </Tooltip>
                    )}

                    {/* Send Button */}
                    <Tooltip title={loading ? "Arrêter" : "Envoyer"}>
                      <IconButton
                        onClick={loading ? () => {
                          setLoading(false);
                        } : handleSend}
                        disabled={isAnalyzing || (!loading && !input.trim() && !uploadedFile)}
                        sx={{
                          bgcolor: 'primary.main',
                          color: 'primary.contrastText',
                          borderRadius: '50%',
                          width: 40,
                          height: 40,
                          '&:hover': {
                            bgcolor: 'primary.dark',
                          },
                          '&.Mui-disabled': {
                            bgcolor: 'grey.300',
                            color: 'grey.500',
                          }
                        }}
                      >
                        {loading ? <StopIcon fontSize="small" /> : <SendIcon fontSize="small" />}
                      </IconButton>
                    </Tooltip>
                  </Stack>
                </Stack>

                {/* Recording Indicator */}
                {isRecording && (
                  <Alert severity="info" sx={{ mt: 1, borderRadius: 2 }}>
                    <Stack direction="row" spacing={1} alignItems="center">
                      <CircularProgress size={16} />
                      <Typography variant="body2">
                        Enregistrement en cours... Parlez maintenant.
                      </Typography>
                    </Stack>
                  </Alert>
                )}
              </Box>
            </Box>
          </CardContent>
        </Card>
      </Box>

      {/* Dialog de renommage */}
      <Dialog open={!!renameTarget} onClose={() => setRenameTarget(null)} maxWidth="xs" fullWidth>
        <DialogTitle>Renommer la conversation</DialogTitle>
        <DialogContent>
          <TextField
            autoFocus
            fullWidth
            value={renameValue}
            onChange={(e) => setRenameValue(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleRename()}
            sx={{ mt: 1 }}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setRenameTarget(null)}>Annuler</Button>
          <Button variant="contained" onClick={handleRename} disabled={!renameValue.trim()}>
            Enregistrer
          </Button>
        </DialogActions>
      </Dialog>

      {/* Dialog coach oral : analyse du discours */}
      <Dialog open={oralOpen} onClose={() => !oralLoading && setOralOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <RecordVoiceOverIcon color="primary" />
          Analyser mon discours oral
        </DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            Collez le texte de votre exposé (ou son transcription) pour obtenir une analyse du rythme,
            de la structure et des questions pièges du jury.
          </Typography>
          <TextField
            fullWidth
            multiline
            minRows={6}
            maxRows={12}
            label="Texte de votre discours"
            value={oralText}
            onChange={(e) => setOralText(e.target.value)}
            disabled={oralLoading}
            sx={{ mb: 2 }}
          />
          <Stack direction="row" spacing={2}>
            <TextField
              size="small"
              type="number"
              label="Durée allouée (min)"
              value={oralMinutes}
              onChange={(e) => setOralMinutes(Math.max(1, parseInt(e.target.value) || 15))}
              disabled={oralLoading}
              sx={{ width: 180 }}
              inputProps={{ min: 1, max: 60 }}
            />
            <TextField
              size="small"
              fullWidth
              label="Titre du projet (optionnel)"
              value={oralTitle}
              onChange={(e) => setOralTitle(e.target.value)}
              disabled={oralLoading}
            />
          </Stack>
          {oralLoading && (
            <Alert severity="info" sx={{ mt: 2 }}>
              <Stack direction="row" spacing={1} alignItems="center">
                <CircularProgress size={16} />
                <Typography variant="body2">Analyse du discours en cours...</Typography>
              </Stack>
            </Alert>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOralOpen(false)} disabled={oralLoading}>Annuler</Button>
          <Button
            variant="contained"
            onClick={handleOralAnalysis}
            disabled={oralLoading || !oralText.trim()}
            startIcon={oralLoading ? <CircularProgress size={16} /> : <RecordVoiceOverIcon />}
          >
            {oralLoading ? 'Analyse...' : 'Analyser'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
