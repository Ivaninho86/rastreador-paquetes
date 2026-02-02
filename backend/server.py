from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timedelta
import jwt
from passlib.context import CryptContext
from emergentintegrations.llm.chat import LlmChat, UserMessage
import json

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
JWT_SECRET = os.environ.get('JWT_SECRET', 'default_secret_key')
JWT_ALGORITHM = os.environ.get('JWT_ALGORITHM', 'HS256')
JWT_EXPIRATION_HOURS = 24 * 7  # 7 days

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# LLM Configuration
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')

# Security
security = HTTPBearer()

app = FastAPI(title="UP! Medical Protocols API")
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ========================
# MODELS
# ========================

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str
    language: str = "es"  # es or pt

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    language: str
    is_premium: bool
    created_at: datetime
    completed_protocols: List[str] = []
    test_scores: Dict[str, int] = {}

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class ProtocolResponse(BaseModel):
    id: str
    title: str
    title_pt: str
    description: str
    description_pt: str
    category: str
    content: str
    content_pt: str
    is_premium_only: bool
    icon: str
    color: str

class QuizQuestion(BaseModel):
    id: str
    question: str
    options: List[str]
    correct_index: int

class QuizGenerateRequest(BaseModel):
    protocol_id: str
    num_questions: int = 5
    language: str = "es"

class QuizGenerateResponse(BaseModel):
    quiz_id: str
    protocol_id: str
    questions: List[Dict[str, Any]]

class QuizAnswer(BaseModel):
    question_id: str
    selected_index: int

class QuizEvaluateRequest(BaseModel):
    quiz_id: str
    answers: List[QuizAnswer]

class QuizEvaluateResponse(BaseModel):
    quiz_id: str
    total_questions: int
    correct_answers: int
    score_percentage: int
    passed: bool
    results: List[Dict[str, Any]]

class SubscriptionUpdate(BaseModel):
    action: str  # "upgrade" or "downgrade"

# ========================
# AUTH HELPERS
# ========================

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(user_id: str) -> str:
    expire = datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
    payload = {
        "sub": user_id,
        "exp": expire,
        "iat": datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def decode_access_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload.get("sub")
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    user_id = decode_access_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    
    user = await db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    
    return user

# ========================
# MEDICAL PROTOCOLS DATA
# ========================

MEDICAL_PROTOCOLS = [
    {
        "id": "bls-acls-2026",
        "title": "BLS/ACLS 2026",
        "title_pt": "SBV/SAV 2026",
        "description": "Soporte Vital Básico y Avanzado según AHA 2026",
        "description_pt": "Suporte Básico e Avançado de Vida segundo AHA 2026",
        "category": "resuscitation",
        "icon": "heart-pulse",
        "color": "#EF4444",
        "is_premium_only": False,
        "content": """# BLS/ACLS 2026 - Guía Actualizada

## Cadena de Supervivencia 2026
1. **Reconocimiento precoz** y activación del sistema de emergencias
2. **RCP de alta calidad** inmediata
3. **Desfibrilación** temprana
4. **Soporte vital avanzado** efectivo
5. **Cuidados post-paro** integrados
6. **Recuperación** y rehabilitación

## RCP de Alta Calidad
- **Frecuencia de compresiones**: 100-120/min
- **Profundidad**: 5-6 cm en adultos
- **Retroceso torácico completo**: permitir expansión total
- **Minimizar interrupciones**: <10 segundos
- **Relación compresiones:ventilaciones**: 30:2 (sin vía aérea avanzada)
- **Ventilaciones con vía aérea avanzada**: 1 cada 6 segundos (10/min)

## Algoritmo de Paro Cardíaco
### Ritmos Desfibrilables (FV/TVSP)
1. Descarga inmediata (bifásica 120-200J)
2. RCP 2 minutos
3. Adrenalina 1mg IV cada 3-5 min (después 2ª descarga)
4. Amiodarona 300mg IV (después 3ª descarga)
5. Considerar causas reversibles (5H/5T)

### Ritmos No Desfibrilables (Asistolia/AESP)
1. RCP 2 minutos
2. Adrenalina 1mg IV cada 3-5 min (inmediatamente)
3. Buscar y tratar causas reversibles

## 5H y 5T (Causas Reversibles)
**5H**: Hipoxia, Hipovolemia, Hipo/Hiperpotasemia, Hipotermia, H+ (acidosis)
**5T**: Tensión neumotórax, Taponamiento cardíaco, Toxinas, Trombosis pulmonar, Trombosis coronaria

## Cuidados Post-Paro
- **Objetivo temperatura**: 32-36°C durante 24h
- **Objetivo PaO2**: 94-98%
- **Objetivo PAM**: >65 mmHg
- **Control glucémico**: 140-180 mg/dL
- **Coronariografía**: considerar si IAMCEST""",
        "content_pt": """# SBV/SAV 2026 - Guia Atualizado

## Cadeia de Sobrevivência 2026
1. **Reconhecimento precoce** e ativação do sistema de emergência
2. **RCP de alta qualidade** imediata
3. **Desfibrilação** precoce
4. **Suporte avançado de vida** efetivo
5. **Cuidados pós-parada** integrados
6. **Recuperação** e reabilitação

## RCP de Alta Qualidade
- **Frequência de compressões**: 100-120/min
- **Profundidade**: 5-6 cm em adultos
- **Retorno torácico completo**: permitir expansão total
- **Minimizar interrupções**: <10 segundos
- **Relação compressões:ventilações**: 30:2 (sem via aérea avançada)
- **Ventilações com via aérea avançada**: 1 a cada 6 segundos (10/min)

## Algoritmo de Parada Cardíaca
### Ritmos Chocáveis (FV/TVSP)
1. Choque imediato (bifásico 120-200J)
2. RCP 2 minutos
3. Adrenalina 1mg IV a cada 3-5 min (após 2º choque)
4. Amiodarona 300mg IV (após 3º choque)
5. Considerar causas reversíveis (5H/5T)

### Ritmos Não Chocáveis (Assistolia/AESP)
1. RCP 2 minutos
2. Adrenalina 1mg IV a cada 3-5 min (imediatamente)
3. Buscar e tratar causas reversíveis

## 5H e 5T (Causas Reversíveis)
**5H**: Hipóxia, Hipovolemia, Hipo/Hipercalemia, Hipotermia, H+ (acidose)
**5T**: Tensão pneumotórax, Tamponamento cardíaco, Toxinas, Trombose pulmonar, Trombose coronária

## Cuidados Pós-Parada
- **Objetivo temperatura**: 32-36°C durante 24h
- **Objetivo PaO2**: 94-98%
- **Objetivo PAM**: >65 mmHg
- **Controle glicêmico**: 140-180 mg/dL
- **Coronariografia**: considerar se IAMCEST"""
    },
    {
        "id": "manchester-triage-2026",
        "title": "Triaje Manchester 2026",
        "title_pt": "Triagem Manchester 2026",
        "description": "Sistema de Triaje Manchester actualizado",
        "description_pt": "Sistema de Triagem Manchester atualizado",
        "category": "triage",
        "icon": "clipboard-list",
        "color": "#F59E0B",
        "is_premium_only": False,
        "content": """# Sistema de Triaje Manchester 2026

## Niveles de Prioridad

### 🔴 ROJO - Emergente (0 min)
- Compromiso de vía aérea
- Respiración inadecuada
- Shock
- Convulsión activa
- Niño que no responde
- Dolor severo

### 🟠 NARANJA - Muy Urgente (10 min)
- Alteración del nivel de consciencia
- Dolor severo
- Hemorragia mayor incontrolable
- Historia de pérdida de consciencia
- Temperatura >41°C o <35°C
- Déficit neurológico agudo

### 🟡 AMARILLO - Urgente (60 min)
- Dolor moderado
- Vómitos persistentes
- Historia de evento significativo
- Temperatura 38.5-41°C
- Problema reciente (<7 días)
- Adulto caliente

### 🟢 VERDE - Estándar (120 min)
- Problema reciente
- Dolor leve
- Vómitos
- Inflamación
- Problema crónico estable

### 🔵 AZUL - No Urgente (240 min)
- Problema crónico conocido
- Seguimiento
- Certificados
- Información

## Discriminadores Generales
1. **¿Está en riesgo vital?** → ROJO
2. **¿Está muy enfermo?** → NARANJA
3. **¿Necesita atención pronto?** → AMARILLO
4. **¿Puede esperar?** → VERDE/AZUL

## Flujogramas Específicos
- Dolor torácico
- Disnea
- Dolor abdominal
- Trauma
- Pediatría
- Obstetricia""",
        "content_pt": """# Sistema de Triagem Manchester 2026

## Níveis de Prioridade

### 🔴 VERMELHO - Emergente (0 min)
- Comprometimento de via aérea
- Respiração inadequada
- Choque
- Convulsão ativa
- Criança que não responde
- Dor severa

### 🟠 LARANJA - Muito Urgente (10 min)
- Alteração do nível de consciência
- Dor severa
- Hemorragia maior incontrolável
- História de perda de consciência
- Temperatura >41°C ou <35°C
- Déficit neurológico agudo

### 🟡 AMARELO - Urgente (60 min)
- Dor moderada
- Vômitos persistentes
- História de evento significativo
- Temperatura 38.5-41°C
- Problema recente (<7 dias)
- Adulto com febre

### 🟢 VERDE - Padrão (120 min)
- Problema recente
- Dor leve
- Vômitos
- Inflamação
- Problema crônico estável

### 🔵 AZUL - Não Urgente (240 min)
- Problema crônico conhecido
- Seguimento
- Certificados
- Informação

## Discriminadores Gerais
1. **Está em risco vital?** → VERMELHO
2. **Está muito doente?** → LARANJA
3. **Precisa de atendimento em breve?** → AMARELO
4. **Pode esperar?** → VERDE/AZUL

## Fluxogramas Específicos
- Dor torácica
- Dispneia
- Dor abdominal
- Trauma
- Pediatria
- Obstetrícia"""
    },
    {
        "id": "sepsis-2026",
        "title": "Sepsis y Shock Séptico",
        "title_pt": "Sepse e Choque Séptico",
        "description": "Manejo de sepsis según Surviving Sepsis 2026",
        "description_pt": "Manejo de sepse segundo Surviving Sepsis 2026",
        "category": "critical_care",
        "icon": "bacteria",
        "color": "#8B5CF6",
        "is_premium_only": True,
        "content": """# Sepsis y Shock Séptico 2026

## Definiciones (Sepsis-3 Actualizado)

### Sepsis
Disfunción orgánica amenazante para la vida causada por respuesta desregulada del huésped a la infección.
- **SOFA ≥2 puntos** sobre el basal

### Shock Séptico
- Sepsis + necesidad de vasopresores (PAM ≥65)
- Lactato >2 mmol/L a pesar de resucitación adecuada

## qSOFA (Quick SOFA) - Screening
≥2 criterios = alto riesgo
- Frecuencia respiratoria ≥22/min
- Alteración del estado mental
- PAS ≤100 mmHg

## Bundle de la Primera Hora (HORA-1)

### ✅ Medir lactato
- Si >2 mmol/L, repetir en 2-4h

### ✅ Hemocultivos antes de antibióticos
- 2 sets (aerobio + anaerobio)
- De diferentes sitios

### ✅ Antibióticos de amplio espectro
- **EN LA PRIMERA HORA**
- Adecuar según foco sospechado
- Desescalar en 48-72h según cultivos

### ✅ Fluidos cristaloides
- 30 mL/kg en las primeras 3h si hipotensión o lactato ≥4
- Cristaloides balanceados preferidos

### ✅ Vasopresores si hipotensión persiste
- Objetivo PAM ≥65 mmHg
- Noradrenalina primera línea
- Añadir vasopresina si noradrenalina >0.25-0.5 mcg/kg/min

## Antibióticos Empíricos Sugeridos

### Neumonía comunitaria grave
- Ceftriaxona + Azitromicina
- O Levofloxacino monoterapia

### Infección abdominal
- Piperacilina/Tazobactam
- O Meropenem si riesgo de BLEE

### Infección urinaria complicada
- Ceftriaxona
- Piperacilina/Tazobactam si riesgo

### Infección de piel/tejidos blandos
- Piperacilina/Tazobactam
- Añadir Vancomicina si sospecha SAMR

## Control del Foco
- Identificar y controlar en las primeras 6-12h
- Drenaje de abscesos
- Desbridamiento de tejido necrótico
- Retirada de dispositivos infectados""",
        "content_pt": """# Sepse e Choque Séptico 2026

## Definições (Sepsis-3 Atualizado)

### Sepse
Disfunção orgânica ameaçadora à vida causada por resposta desregulada do hospedeiro à infecção.
- **SOFA ≥2 pontos** acima do basal

### Choque Séptico
- Sepse + necessidade de vasopressores (PAM ≥65)
- Lactato >2 mmol/L apesar de ressuscitação adequada

## qSOFA (Quick SOFA) - Triagem
≥2 critérios = alto risco
- Frequência respiratória ≥22/min
- Alteração do estado mental
- PAS ≤100 mmHg

## Bundle da Primeira Hora (HORA-1)

### ✅ Medir lactato
- Se >2 mmol/L, repetir em 2-4h

### ✅ Hemoculturas antes de antibióticos
- 2 sets (aeróbio + anaeróbio)
- De diferentes sítios

### ✅ Antibióticos de amplo espectro
- **NA PRIMEIRA HORA**
- Adequar segundo foco suspeito
- Desescalonar em 48-72h segundo culturas

### ✅ Fluidos cristaloides
- 30 mL/kg nas primeiras 3h se hipotensão ou lactato ≥4
- Cristaloides balanceados preferidos

### ✅ Vasopressores se hipotensão persistir
- Objetivo PAM ≥65 mmHg
- Noradrenalina primeira linha
- Adicionar vasopressina se noradrenalina >0.25-0.5 mcg/kg/min

## Antibióticos Empíricos Sugeridos

### Pneumonia comunitária grave
- Ceftriaxona + Azitromicina
- Ou Levofloxacino monoterapia

### Infecção abdominal
- Piperacilina/Tazobactam
- Ou Meropenem se risco de ESBL

### Infecção urinária complicada
- Ceftriaxona
- Piperacilina/Tazobactam se risco

### Infecção de pele/tecidos moles
- Piperacilina/Tazobactam
- Adicionar Vancomicina se suspeita MRSA

## Controle do Foco
- Identificar e controlar nas primeiras 6-12h
- Drenagem de abscessos
- Desbridamento de tecido necrótico
- Retirada de dispositivos infectados"""
    },
    {
        "id": "stroke-2026",
        "title": "ACV/Stroke",
        "title_pt": "AVC/Stroke",
        "description": "Código Ictus y manejo del ACV agudo",
        "description_pt": "Código AVC e manejo do AVC agudo",
        "category": "neurology",
        "icon": "brain",
        "color": "#06B6D4",
        "is_premium_only": True,
        "content": """# ACV/Stroke - Guía 2026

## Tiempo es Cerebro
- **4.4 millones de neuronas mueren por minuto** sin tratamiento
- Ventana terapéutica: "cuanto antes, mejor"

## Reconocimiento - Escala FAST
- **F**ace: Asimetría facial
- **A**rms: Debilidad de brazo
- **S**peech: Alteración del habla
- **T**ime: Tiempo de inicio

## Escala NIHSS (Resumen)
| Puntuación | Gravedad |
|------------|----------|
| 0 | Sin déficit |
| 1-4 | Leve |
| 5-15 | Moderado |
| 16-20 | Moderado-Grave |
| 21-42 | Grave |

## Ventanas Terapéuticas

### Trombólisis IV (Alteplase/Tenecteplase)
- **0-4.5 horas** desde inicio de síntomas
- Dosis Alteplase: 0.9 mg/kg (máx 90mg)
  - 10% en bolo
  - 90% en infusión 60 min
- Tenecteplase: 0.25 mg/kg (máx 25mg) - bolo único

### Trombectomía Mecánica
- **0-6 horas**: indicación estándar
- **6-24 horas**: con criterios de imagen favorable (DAWN/DEFUSE-3)
- Oclusión de gran vaso: ACI, M1, M2 proximal

## Criterios de Exclusión para Trombólisis
- ACV o TCE en últimos 3 meses
- Historia de hemorragia intracraneal
- Cirugía mayor en 14 días
- Punción arterial en sitio no compresible en 7 días
- PA >185/110 mmHg no controlable
- Glucosa <50 o >400 mg/dL
- INR >1.7, Plaquetas <100.000
- Hemorragia activa

## Manejo de la PA en ACV
### ACV Isquémico
- **Pre-trombólisis**: <185/110 mmHg
- **Post-trombólisis (24h)**: <180/105 mmHg
- **Sin trombólisis**: permitir hasta 220/120 (reducir si >220/120)

### ACV Hemorrágico
- **Objetivo**: PAS 140-160 mmHg
- Reducción rápida si PAS >180

## Control Glucémico
- Objetivo: 140-180 mg/dL
- Tratar hipoglucemia inmediatamente
- Evitar soluciones glucosadas""",
        "content_pt": """# AVC/Stroke - Guia 2026

## Tempo é Cérebro
- **4.4 milhões de neurônios morrem por minuto** sem tratamento
- Janela terapêutica: "quanto antes, melhor"

## Reconhecimento - Escala FAST
- **F**ace: Assimetria facial
- **A**rms: Fraqueza do braço
- **S**peech: Alteração da fala
- **T**ime: Tempo de início

## Escala NIHSS (Resumo)
| Pontuação | Gravidade |
|-----------|----------|
| 0 | Sem déficit |
| 1-4 | Leve |
| 5-15 | Moderado |
| 16-20 | Moderado-Grave |
| 21-42 | Grave |

## Janelas Terapêuticas

### Trombólise IV (Alteplase/Tenecteplase)
- **0-4.5 horas** desde início dos sintomas
- Dose Alteplase: 0.9 mg/kg (máx 90mg)
  - 10% em bolus
  - 90% em infusão 60 min
- Tenecteplase: 0.25 mg/kg (máx 25mg) - bolus único

### Trombectomia Mecânica
- **0-6 horas**: indicação padrão
- **6-24 horas**: com critérios de imagem favorável (DAWN/DEFUSE-3)
- Oclusão de grande vaso: ACI, M1, M2 proximal

## Critérios de Exclusão para Trombólise
- AVC ou TCE nos últimos 3 meses
- História de hemorragia intracraniana
- Cirurgia maior em 14 dias
- Punção arterial em sítio não compressível em 7 dias
- PA >185/110 mmHg não controlável
- Glicose <50 ou >400 mg/dL
- INR >1.7, Plaquetas <100.000
- Hemorragia ativa

## Manejo da PA no AVC
### AVC Isquêmico
- **Pré-trombólise**: <185/110 mmHg
- **Pós-trombólise (24h)**: <180/105 mmHg
- **Sem trombólise**: permitir até 220/120 (reduzir se >220/120)

### AVC Hemorrágico
- **Objetivo**: PAS 140-160 mmHg
- Redução rápida se PAS >180

## Controle Glicêmico
- Objetivo: 140-180 mg/dL
- Tratar hipoglicemia imediatamente
- Evitar soluções glicosadas"""
    },
    {
        "id": "trauma-atls-2026",
        "title": "Trauma ATLS",
        "title_pt": "Trauma ATLS",
        "description": "Manejo inicial del paciente politraumatizado",
        "description_pt": "Manejo inicial do paciente politraumatizado",
        "category": "trauma",
        "icon": "ambulance",
        "color": "#DC2626",
        "is_premium_only": False,
        "content": """# Trauma ATLS 2026

## ABCDE del Trauma

### A - Airway (Vía Aérea) + Control Cervical
- Permeabilidad de vía aérea
- Inmovilización cervical en línea
- Indicaciones de vía aérea definitiva:
  - GCS ≤8
  - Incapacidad de mantener vía aérea
  - Quemadura inhalatoria
  - Trauma facial severo

### B - Breathing (Ventilación)
- Inspección, palpación, percusión, auscultación
- Identificar y tratar:
  - Neumotórax a tensión (descompresión inmediata)
  - Neumotórax abierto (sello de 3 lados)
  - Hemotórax masivo (>1500mL inicial o >200mL/h)
  - Tórax inestable (analgesia + considerar VM)

### C - Circulation (Circulación)
- Control de hemorragia externa (presión directa)
- 2 vías IV gruesas (16-18G)
- Reanimación con cristaloides o sangre
- **Transfusión masiva**: relación 1:1:1 (GR:Plasma:Plaquetas)
- Ácido tranexámico: 1g IV en <3h desde trauma

### D - Disability (Neurológico)
- Glasgow Coma Scale (GCS)
- Pupilas (tamaño, simetría, reactividad)
- Lateralización motora
- Glucemia capilar

### E - Exposure (Exposición)
- Desnudar completamente
- Prevenir hipotermia
- Examen completo
- Log roll para espalda

## Clasificación del Shock Hemorrágico

| Clase | Pérdida | FC | PA | Diuresis | Mental |
|-------|---------|-----|-----|----------|--------|
| I | <15% (<750mL) | <100 | Normal | >30 | Ansioso |
| II | 15-30% (750-1500) | 100-120 | Normal | 20-30 | Ansioso |
| III | 30-40% (1500-2000) | 120-140 | Baja | 5-15 | Confuso |
| IV | >40% (>2000mL) | >140 | Muy baja | <5 | Letárgico |

## Estudios Iniciales
- FAST (Focused Assessment with Sonography for Trauma)
- Rx lateral cervical, tórax AP, pelvis AP
- TC body si hemodinámicamente estable

## Criterios de Activación del Equipo de Trauma
- Mecanismo de alta energía
- Signos vitales anormales
- Lesiones anatómicas graves
- Condiciones especiales (embarazo, anticoagulación)""",
        "content_pt": """# Trauma ATLS 2026

## ABCDE do Trauma

### A - Airway (Via Aérea) + Controle Cervical
- Permeabilidade da via aérea
- Imobilização cervical em linha
- Indicações de via aérea definitiva:
  - GCS ≤8
  - Incapacidade de manter via aérea
  - Queimadura inalatória
  - Trauma facial severo

### B - Breathing (Ventilação)
- Inspeção, palpação, percussão, ausculta
- Identificar e tratar:
  - Pneumotórax hipertensivo (descompressão imediata)
  - Pneumotórax aberto (selo de 3 lados)
  - Hemotórax maciço (>1500mL inicial ou >200mL/h)
  - Tórax instável (analgesia + considerar VM)

### C - Circulation (Circulação)
- Controle de hemorragia externa (pressão direta)
- 2 acessos IV grossos (16-18G)
- Reanimação com cristaloides ou sangue
- **Transfusão maciça**: relação 1:1:1 (CH:Plasma:Plaquetas)
- Ácido tranexâmico: 1g IV em <3h desde trauma

### D - Disability (Neurológico)
- Glasgow Coma Scale (GCS)
- Pupilas (tamanho, simetria, reatividade)
- Lateralização motora
- Glicemia capilar

### E - Exposure (Exposição)
- Despir completamente
- Prevenir hipotermia
- Exame completo
- Log roll para costas

## Classificação do Choque Hemorrágico

| Classe | Perda | FC | PA | Diurese | Mental |
|--------|-------|-----|-----|---------|--------|
| I | <15% (<750mL) | <100 | Normal | >30 | Ansioso |
| II | 15-30% (750-1500) | 100-120 | Normal | 20-30 | Ansioso |
| III | 30-40% (1500-2000) | 120-140 | Baixa | 5-15 | Confuso |
| IV | >40% (>2000mL) | >140 | Muito baixa | <5 | Letárgico |

## Estudos Iniciais
- FAST (Focused Assessment with Sonography for Trauma)
- Rx lateral cervical, tórax AP, pelve AP
- TC body se hemodinamicamente estável

## Critérios de Ativação da Equipe de Trauma
- Mecanismo de alta energia
- Sinais vitais anormais
- Lesões anatômicas graves
- Condições especiais (gravidez, anticoagulação)"""
    },
    {
        "id": "acs-2026",
        "title": "Síndrome Coronario Agudo",
        "title_pt": "Síndrome Coronariana Aguda",
        "description": "Manejo del IAMCEST e IAMSEST 2026",
        "description_pt": "Manejo do IAMCEST e IAMSEST 2026",
        "category": "cardiology",
        "icon": "heart",
        "color": "#E11D48",
        "is_premium_only": True,
        "content": """# Síndrome Coronario Agudo 2026

## Clasificación
- **IAMCEST**: Elevación ST ≥1mm en 2 derivaciones contiguas
- **IAMSEST**: Sin elevación ST + troponina elevada
- **Angina Inestable**: Sin elevación ST + troponina normal

## IAMCEST - Tiempo es Músculo

### Tiempos Objetivo
- **Puerta-ECG**: <10 minutos
- **Puerta-Aguja** (fibrinólisis): <30 minutos
- **Puerta-Balón** (ICP primaria): <90 minutos (<120 si traslado)

### ICP Primaria (Preferida)
Indicada si:
- Disponible en <120 min
- Shock cardiogénico
- Contraindicación para fibrinólisis
- Duda diagnóstica

### Fibrinólisis
Indicada si:
- ICP no disponible en <120 min
- <12h desde inicio síntomas
- Sin contraindicaciones

**Agentes**: Tenecteplase (preferido), Alteplase, Reteplase

## Tratamiento Antitrombótico

### Antiplaquetarios
- **AAS**: 150-300mg carga, 75-100mg mantenimiento
- **Inhibidor P2Y12**: 
  - Ticagrelor 180mg carga, 90mg/12h (preferido)
  - Prasugrel 60mg carga, 10mg/día (si ICP)
  - Clopidogrel 600mg carga, 75mg/día (alternativa)

### Anticoagulación
- **ICP**: Heparina no fraccionada o Bivalirudina
- **Fibrinólisis**: Enoxaparina preferida

## IAMSEST/AI - Estratificación de Riesgo

### Muy Alto Riesgo (ICP <2h)
- Inestabilidad hemodinámica/Shock
- Dolor torácico recurrente refractario
- Arritmias amenazantes
- Complicaciones mecánicas
- Insuficiencia cardíaca aguda

### Alto Riesgo (ICP <24h)
- Troponina elevada compatible con IAM
- Cambios dinámicos ST/T
- GRACE score >140

### Riesgo Intermedio (ICP <72h)
- Diabetes mellitus
- ERC (TFG <60)
- FEVI <40%
- Post-ICP previo
- GRACE 109-140

## MONA (Tratamiento Inicial)
- **M**orfina: 2-4mg IV si dolor severo (con precaución)
- **O**xígeno: Solo si SatO2 <90%
- **N**itratos: 0.4mg SL cada 5min (3 dosis) - NO si hipotensión, IAMVD, sildenafilo
- **A**AS: 150-300mg VO

## Complicaciones
- Arritmias (FV, TV, bradicardia, bloqueos)
- Insuficiencia cardíaca
- Shock cardiogénico
- Complicaciones mecánicas (rotura septal, rotura pared libre, insuficiencia mitral)""",
        "content_pt": """# Síndrome Coronariana Aguda 2026

## Classificação
- **IAMCEST**: Elevação ST ≥1mm em 2 derivações contíguas
- **IAMSEST**: Sem elevação ST + troponina elevada
- **Angina Instável**: Sem elevação ST + troponina normal

## IAMCEST - Tempo é Músculo

### Tempos Objetivo
- **Porta-ECG**: <10 minutos
- **Porta-Agulha** (fibrinólise): <30 minutos
- **Porta-Balão** (ICP primária): <90 minutos (<120 se transferência)

### ICP Primária (Preferida)
Indicada se:
- Disponível em <120 min
- Choque cardiogênico
- Contraindicação para fibrinólise
- Dúvida diagnóstica

### Fibrinólise
Indicada se:
- ICP não disponível em <120 min
- <12h desde início dos sintomas
- Sem contraindicações

**Agentes**: Tenecteplase (preferido), Alteplase, Reteplase

## Tratamento Antitrombótico

### Antiplaquetários
- **AAS**: 150-300mg carga, 75-100mg manutenção
- **Inibidor P2Y12**: 
  - Ticagrelor 180mg carga, 90mg/12h (preferido)
  - Prasugrel 60mg carga, 10mg/dia (se ICP)
  - Clopidogrel 600mg carga, 75mg/dia (alternativa)

### Anticoagulação
- **ICP**: Heparina não fracionada ou Bivalirudina
- **Fibrinólise**: Enoxaparina preferida

## IAMSEST/AI - Estratificação de Risco

### Muito Alto Risco (ICP <2h)
- Instabilidade hemodinâmica/Choque
- Dor torácica recorrente refratária
- Arritmias ameaçadoras
- Complicações mecânicas
- Insuficiência cardíaca aguda

### Alto Risco (ICP <24h)
- Troponina elevada compatível com IAM
- Alterações dinâmicas ST/T
- GRACE score >140

### Risco Intermediário (ICP <72h)
- Diabetes mellitus
- DRC (TFG <60)
- FEVI <40%
- Pós-ICP prévio
- GRACE 109-140

## MONA (Tratamento Inicial)
- **M**orfina: 2-4mg IV se dor severa (com precaução)
- **O**xigênio: Só se SatO2 <90%
- **N**itratos: 0.4mg SL a cada 5min (3 doses) - NÃO se hipotensão, IAMVD, sildenafil
- **A**AS: 150-300mg VO

## Complicações
- Arritmias (FV, TV, bradicardia, bloqueios)
- Insuficiência cardíaca
- Choque cardiogênico
- Complicações mecânicas (rotura septal, rotura parede livre, insuficiência mitral)"""
    },
    {
        "id": "airway-2026",
        "title": "Vía Aérea Difícil",
        "title_pt": "Via Aérea Difícil",
        "description": "Algoritmo de vía aérea difícil 2026",
        "description_pt": "Algoritmo de via aérea difícil 2026",
        "category": "airway",
        "icon": "wind",
        "color": "#0EA5E9",
        "is_premium_only": False,
        "content": """# Manejo de Vía Aérea Difícil 2026

## Predictores de Vía Aérea Difícil

### LEMON (Intubación Difícil)
- **L**ook: Aspecto facial (trauma, obesidad, barba)
- **E**valuate 3-3-2: Apertura oral, distancia mentón-hioides, tiroides-boca
- **M**allampati: I-IV
- **O**bstruction: Epiglotitis, absceso, tumor
- **N**eck: Movilidad cervical limitada

### MOANS (Ventilación con Mascarilla Difícil)
- **M**ask seal: Barba, trauma facial
- **O**besity/Obstruction
- **A**ge >55 años
- **N**o teeth (edéntulo)
- **S**tiff/Snoring (rigidez, SAHOS)

### RODS (Cricotiroidotomía Difícil)
- **R**adiation/Restricted access
- **O**besity
- **D**istorted anatomy
- **S**urgery/Swelling previo

## Algoritmo de Intubación

### Plan A: Intubación con Videolaringoscopio
1. Posición óptima (sniffing position)
2. Preoxigenación (3 min O2 100%)
3. Inducción de secuencia rápida si indicada
4. Videolaringoscopio + bougie
5. Máximo 3 intentos + 1 por experto

### Plan B: Dispositivos Supraglóticos
- Mascarilla laríngea de 2ª generación
- Máximo 3 intentos
- Verificar posición y ventilación

### Plan C: Ventilación con Mascarilla Facial
- Técnica a 2 manos
- Cánula orofaríngea
- Considerar despertar al paciente

### Plan D: Vía Aérea Quirúrgica (CICO)
- Cricotiroidotomía de emergencia
- Técnica de bisturí-bougie-tubo
- No demorar >1 min

## Secuencia Rápida de Intubación (SRI)

### Preparación (7 P's)
1. **P**reparation: Equipo, plan B/C/D
2. **P**reoxigenation: 3 min O2 100%
3. **P**ressure optimization: Cabecera 30°
4. **P**retreatment: Fentanilo, lidocaína si indicado
5. **P**aralysis + Induction:
   - Propofol 1-2 mg/kg O Ketamina 1-2 mg/kg
   - Rocuronio 1.2 mg/kg O Succinilcolina 1.5 mg/kg
6. **P**lacement: Intubación
7. **P**ost-intubation: Verificación, sedación continua

## Oxigenación Apneica
- O2 nasal 15 L/min durante toda la intubación
- Extiende el tiempo de apnea segura
- Mantener durante toda la secuencia""",
        "content_pt": """# Manejo de Via Aérea Difícil 2026

## Preditores de Via Aérea Difícil

### LEMON (Intubação Difícil)
- **L**ook: Aspecto facial (trauma, obesidade, barba)
- **E**valuate 3-3-2: Abertura oral, distância mento-hioide, tireoide-boca
- **M**allampati: I-IV
- **O**bstruction: Epiglotite, abscesso, tumor
- **N**eck: Mobilidade cervical limitada

### MOANS (Ventilação com Máscara Difícil)
- **M**ask seal: Barba, trauma facial
- **O**besity/Obstruction
- **A**ge >55 anos
- **N**o teeth (edêntulo)
- **S**tiff/Snoring (rigidez, SAHOS)

### RODS (Cricotireoidotomia Difícil)
- **R**adiation/Restricted access
- **O**besity
- **D**istorted anatomy
- **S**urgery/Swelling prévio

## Algoritmo de Intubação

### Plano A: Intubação com Videolaringoscópio
1. Posição ótima (sniffing position)
2. Pré-oxigenação (3 min O2 100%)
3. Indução de sequência rápida se indicada
4. Videolaringoscópio + bougie
5. Máximo 3 tentativas + 1 por especialista

### Plano B: Dispositivos Supraglóticos
- Máscara laríngea de 2ª geração
- Máximo 3 tentativas
- Verificar posição e ventilação

### Plano C: Ventilação com Máscara Facial
- Técnica a 2 mãos
- Cânula orofaríngea
- Considerar acordar o paciente

### Plano D: Via Aérea Cirúrgica (CICO)
- Cricotireoidotomia de emergência
- Técnica de bisturi-bougie-tubo
- Não demorar >1 min

## Sequência Rápida de Intubação (SRI)

### Preparação (7 P's)
1. **P**reparation: Equipamento, plano B/C/D
2. **P**reoxigenation: 3 min O2 100%
3. **P**ressure optimization: Cabeceira 30°
4. **P**retreatment: Fentanil, lidocaína se indicado
5. **P**aralysis + Induction:
   - Propofol 1-2 mg/kg OU Ketamina 1-2 mg/kg
   - Rocurônio 1.2 mg/kg OU Succinilcolina 1.5 mg/kg
6. **P**lacement: Intubação
7. **P**ost-intubation: Verificação, sedação contínua

## Oxigenação Apneica
- O2 nasal 15 L/min durante toda a intubação
- Estende o tempo de apneia segura
- Manter durante toda a sequência"""
    },
    {
        "id": "tbi-2026",
        "title": "TCE/TBI",
        "title_pt": "TCE/TBI",
        "description": "Traumatismo Craneoencefálico 2026",
        "description_pt": "Traumatismo Cranioencefálico 2026",
        "category": "neurology",
        "icon": "head-side-virus",
        "color": "#7C3AED",
        "is_premium_only": True,
        "content": """# Traumatismo Craneoencefálico 2026

## Clasificación por Gravedad (GCS)
- **TCE Leve**: GCS 14-15
- **TCE Moderado**: GCS 9-13
- **TCE Grave**: GCS 3-8 (requiere IOT)

## Objetivos del Manejo
- Prevenir lesión secundaria
- Mantener perfusión cerebral adecuada
- Evitar hipertensión intracraneal

## Parámetros Objetivo
| Parámetro | Objetivo |
|-----------|----------|
| PPC | 60-70 mmHg |
| PIC | <22 mmHg |
| PAS | >100 mmHg (50-69 años), >110 mmHg (15-49 años) |
| PaO2 | >60 mmHg |
| PaCO2 | 35-40 mmHg |
| SpO2 | >92% |
| Temperatura | 35-37°C |
| Glucemia | 140-180 mg/dL |
| Na | 135-145 mEq/L |
| Hb | >7-9 g/dL |

## Indicaciones de TC Craneal (TCE Leve)
### Criterios de New Orleans
- Cefalea
- Vómitos
- Edad >60 años
- Intoxicación
- Amnesia anterógrada persistente
- Trauma visible sobre clavículas
- Convulsión

### Criterios Canadian CT Head Rule
- GCS <15 a las 2h
- Sospecha de fractura abierta/deprimida
- Signos de fractura de base
- Vómitos ≥2 episodios
- Edad ≥65
- Amnesia >30 min
- Mecanismo peligroso

## Manejo de Hipertensión Intracraneal

### Escalera Terapéutica
1. **Medidas Generales**
   - Cabecera 30°
   - Evitar rotación/flexión cervical
   - Sedoanalgesia
   - Normotermia/Normoglucemia
   - Control convulsiones

2. **Terapia Osmolar**
   - Manitol 20%: 0.25-1 g/kg (bolo)
   - SSH 23.4%: 30mL bolo (o 3% 250mL)
   - Objetivo Na 145-155 mEq/L

3. **Hiperventilación Breve**
   - PaCO2 30-35 mmHg
   - Solo como puente a otras terapias
   - Monitorizar SjvO2 o PtiO2

4. **Coma Barbitúrico**
   - Tiopental o Pentobarbital
   - Titular a supresión de brotes en EEG

5. **Craniectomía Descompresiva**
   - PIC refractaria
   - Lesión ocupante de espacio

## Anticonvulsivantes Profilácticos
- Levetiracetam 500-1000mg/12h IV O
- Fenitoína 15-20 mg/kg carga, luego 100mg/8h
- Duración: 7 días (convulsiones precoces)""",
        "content_pt": """# Traumatismo Cranioencefálico 2026

## Classificação por Gravidade (GCS)
- **TCE Leve**: GCS 14-15
- **TCE Moderado**: GCS 9-13
- **TCE Grave**: GCS 3-8 (requer IOT)

## Objetivos do Manejo
- Prevenir lesão secundária
- Manter perfusão cerebral adequada
- Evitar hipertensão intracraniana

## Parâmetros Objetivo
| Parâmetro | Objetivo |
|-----------|----------|
| PPC | 60-70 mmHg |
| PIC | <22 mmHg |
| PAS | >100 mmHg (50-69 anos), >110 mmHg (15-49 anos) |
| PaO2 | >60 mmHg |
| PaCO2 | 35-40 mmHg |
| SpO2 | >92% |
| Temperatura | 35-37°C |
| Glicemia | 140-180 mg/dL |
| Na | 135-145 mEq/L |
| Hb | >7-9 g/dL |

## Indicações de TC Crânio (TCE Leve)
### Critérios de New Orleans
- Cefaleia
- Vômitos
- Idade >60 anos
- Intoxicação
- Amnésia anterógrada persistente
- Trauma visível acima das clavículas
- Convulsão

### Critérios Canadian CT Head Rule
- GCS <15 às 2h
- Suspeita de fratura aberta/afundada
- Sinais de fratura de base
- Vômitos ≥2 episódios
- Idade ≥65
- Amnésia >30 min
- Mecanismo perigoso

## Manejo de Hipertensão Intracraniana

### Escada Terapêutica
1. **Medidas Gerais**
   - Cabeceira 30°
   - Evitar rotação/flexão cervical
   - Sedoanalgesia
   - Normotermia/Normoglicemia
   - Controle convulsões

2. **Terapia Osmolar**
   - Manitol 20%: 0.25-1 g/kg (bolus)
   - SSH 23.4%: 30mL bolus (ou 3% 250mL)
   - Objetivo Na 145-155 mEq/L

3. **Hiperventilação Breve**
   - PaCO2 30-35 mmHg
   - Só como ponte para outras terapias
   - Monitorizar SjvO2 ou PtiO2

4. **Coma Barbitúrico**
   - Tiopental ou Pentobarbital
   - Titular a supressão de surtos no EEG

5. **Craniectomia Descompressiva**
   - PIC refratária
   - Lesão com efeito de massa

## Anticonvulsivantes Profiláticos
- Levetiracetam 500-1000mg/12h IV OU
- Fenitoína 15-20 mg/kg carga, depois 100mg/8h
- Duração: 7 dias (convulsões precoces)"""
    }
]

# ========================
# AUTH ENDPOINTS
# ========================

@api_router.post("/auth/register", response_model=TokenResponse)
async def register(user: UserCreate):
    # Check if user exists
    existing = await db.users.find_one({"email": user.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create user
    user_id = str(uuid.uuid4())
    user_doc = {
        "id": user_id,
        "email": user.email,
        "password_hash": hash_password(user.password),
        "name": user.name,
        "language": user.language,
        "is_premium": False,
        "created_at": datetime.utcnow(),
        "completed_protocols": [],
        "test_scores": {}
    }
    
    await db.users.insert_one(user_doc)
    
    # Generate token
    token = create_access_token(user_id)
    
    return TokenResponse(
        access_token=token,
        user=UserResponse(
            id=user_id,
            email=user.email,
            name=user.name,
            language=user.language,
            is_premium=False,
            created_at=user_doc["created_at"],
            completed_protocols=[],
            test_scores={}
        )
    )

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    if not verify_password(credentials.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    token = create_access_token(user["id"])
    
    return TokenResponse(
        access_token=token,
        user=UserResponse(
            id=user["id"],
            email=user["email"],
            name=user["name"],
            language=user.get("language", "es"),
            is_premium=user.get("is_premium", False),
            created_at=user["created_at"],
            completed_protocols=user.get("completed_protocols", []),
            test_scores=user.get("test_scores", {})
        )
    )

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(
        id=current_user["id"],
        email=current_user["email"],
        name=current_user["name"],
        language=current_user.get("language", "es"),
        is_premium=current_user.get("is_premium", False),
        created_at=current_user["created_at"],
        completed_protocols=current_user.get("completed_protocols", []),
        test_scores=current_user.get("test_scores", {})
    )

# ========================
# PROTOCOLS ENDPOINTS
# ========================

@api_router.get("/protocols", response_model=List[ProtocolResponse])
async def get_protocols():
    return [ProtocolResponse(**p) for p in MEDICAL_PROTOCOLS]

@api_router.get("/protocols/{protocol_id}", response_model=ProtocolResponse)
async def get_protocol(protocol_id: str, current_user: dict = Depends(get_current_user)):
    protocol = next((p for p in MEDICAL_PROTOCOLS if p["id"] == protocol_id), None)
    if not protocol:
        raise HTTPException(status_code=404, detail="Protocol not found")
    
    # Check premium access
    if protocol["is_premium_only"] and not current_user.get("is_premium", False):
        raise HTTPException(status_code=403, detail="Premium subscription required")
    
    return ProtocolResponse(**protocol)

@api_router.post("/protocols/{protocol_id}/complete")
async def mark_protocol_complete(protocol_id: str, current_user: dict = Depends(get_current_user)):
    protocol = next((p for p in MEDICAL_PROTOCOLS if p["id"] == protocol_id), None)
    if not protocol:
        raise HTTPException(status_code=404, detail="Protocol not found")
    
    completed = current_user.get("completed_protocols", [])
    if protocol_id not in completed:
        completed.append(protocol_id)
        await db.users.update_one(
            {"id": current_user["id"]},
            {"$set": {"completed_protocols": completed}}
        )
    
    return {"message": "Protocol marked as complete", "completed_protocols": completed}

# ========================
# AI QUIZ ENDPOINTS
# ========================

@api_router.post("/quiz/generate", response_model=QuizGenerateResponse)
async def generate_quiz(request: QuizGenerateRequest, current_user: dict = Depends(get_current_user)):
    protocol = next((p for p in MEDICAL_PROTOCOLS if p["id"] == request.protocol_id), None)
    if not protocol:
        raise HTTPException(status_code=404, detail="Protocol not found")
    
    # Check premium access
    if protocol["is_premium_only"] and not current_user.get("is_premium", False):
        raise HTTPException(status_code=403, detail="Premium subscription required")
    
    # Get content based on language
    content = protocol["content_pt"] if request.language == "pt" else protocol["content"]
    title = protocol["title_pt"] if request.language == "pt" else protocol["title"]
    
    # Generate quiz using AI
    try:
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"quiz-{current_user['id']}-{request.protocol_id}",
            system_message="""You are a medical education expert. Generate multiple choice quiz questions based on the provided medical protocol content. 
            
Rules:
- Questions must be clinically relevant and test understanding, not just memorization
- Each question must have exactly 4 options (A, B, C, D)
- Only ONE option should be correct
- Questions should range from basic to intermediate difficulty
- Output ONLY valid JSON, no markdown or extra text

Output format (JSON array):
[
  {
    "question": "Question text here?",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "correct_index": 0
  }
]"""
        ).with_model("openai", "gpt-4.1")
        
        lang_instruction = "Generate questions in Portuguese (Brazilian)." if request.language == "pt" else "Generate questions in Spanish."
        
        prompt = f"""{lang_instruction}

Generate {request.num_questions} multiple choice questions about this medical protocol:

Title: {title}

Content:
{content}

Remember: Output ONLY the JSON array, no markdown formatting."""
        
        response = await chat.send_message(UserMessage(text=prompt))
        
        # Parse the response
        response_text = response.strip()
        # Remove markdown code blocks if present
        if response_text.startswith("```"):
            lines = response_text.split("\n")
            response_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        
        questions_data = json.loads(response_text)
        
        # Create quiz document
        quiz_id = str(uuid.uuid4())
        questions = []
        for i, q in enumerate(questions_data):
            questions.append({
                "id": f"q{i+1}",
                "question": q["question"],
                "options": q["options"],
                "correct_index": q["correct_index"]
            })
        
        quiz_doc = {
            "id": quiz_id,
            "protocol_id": request.protocol_id,
            "user_id": current_user["id"],
            "questions": questions,
            "created_at": datetime.utcnow(),
            "language": request.language
        }
        
        await db.quizzes.insert_one(quiz_doc)
        
        # Return questions without correct answers for the frontend
        safe_questions = [{
            "id": q["id"],
            "question": q["question"],
            "options": q["options"]
        } for q in questions]
        
        return QuizGenerateResponse(
            quiz_id=quiz_id,
            protocol_id=request.protocol_id,
            questions=safe_questions
        )
        
    except Exception as e:
        logger.error(f"Error generating quiz: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating quiz: {str(e)}")

@api_router.post("/quiz/evaluate", response_model=QuizEvaluateResponse)
async def evaluate_quiz(request: QuizEvaluateRequest, current_user: dict = Depends(get_current_user)):
    quiz = await db.quizzes.find_one({"id": request.quiz_id, "user_id": current_user["id"]})
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    
    results = []
    correct_count = 0
    
    for answer in request.answers:
        question = next((q for q in quiz["questions"] if q["id"] == answer.question_id), None)
        if question:
            is_correct = answer.selected_index == question["correct_index"]
            if is_correct:
                correct_count += 1
            results.append({
                "question_id": answer.question_id,
                "question": question["question"],
                "selected_index": answer.selected_index,
                "correct_index": question["correct_index"],
                "is_correct": is_correct,
                "options": question["options"]
            })
    
    total = len(quiz["questions"])
    score = int((correct_count / total) * 100) if total > 0 else 0
    passed = score >= 70
    
    # Update user's test scores
    test_scores = current_user.get("test_scores", {})
    test_scores[quiz["protocol_id"]] = max(test_scores.get(quiz["protocol_id"], 0), score)
    
    await db.users.update_one(
        {"id": current_user["id"]},
        {"$set": {"test_scores": test_scores}}
    )
    
    return QuizEvaluateResponse(
        quiz_id=request.quiz_id,
        total_questions=total,
        correct_answers=correct_count,
        score_percentage=score,
        passed=passed,
        results=results
    )

# ========================
# SUBSCRIPTION ENDPOINTS (MOCKED)
# ========================

@api_router.post("/subscription/update")
async def update_subscription(update: SubscriptionUpdate, current_user: dict = Depends(get_current_user)):
    """Mock subscription update - in production this would integrate with Stripe"""
    if update.action == "upgrade":
        await db.users.update_one(
            {"id": current_user["id"]},
            {"$set": {"is_premium": True}}
        )
        return {"message": "Successfully upgraded to Premium!", "is_premium": True}
    elif update.action == "downgrade":
        await db.users.update_one(
            {"id": current_user["id"]},
            {"$set": {"is_premium": False}}
        )
        return {"message": "Subscription cancelled", "is_premium": False}
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

# ========================
# UTILITY ENDPOINTS
# ========================

@api_router.get("/")
async def root():
    return {"message": "UP! Medical Protocols API", "version": "2026"}

@api_router.get("/health")
async def health():
    return {"status": "healthy"}

# Include the router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
