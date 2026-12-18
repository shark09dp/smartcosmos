# backend/src/schemas

## Propósito
Entrada e saída da API em Pydantic 2. Entradas usam `extra="forbid"` (campo desconhecido = 422).

## Arquivos
| Arquivo | Conteúdo |
|---|---|
| `auth.py` | cadastro (exige `age_confirmed_18` e `accept_terms`), login, saída do usuário |
| `equipment.py` | specs por tipo (câmera, ótica, montagem, filtro), `EquipmentIn`, `RigIn`, `ExposureIn` (por kit ou valores soltos) |
| `admin.py` | edição de usuário e plano, provedor de IA (chave só de escrita), roteamento, configurações gerais |
| `processing.py` | frames (`FrameOut`, `FrameUpdate`, `FrameBulk`), `StackIn`, `ProcessIn` (preset + ajustes com faixa validada + formatos), `CopilotIn`, `JobOut` |
