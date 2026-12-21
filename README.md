<p align="center">
  <img src="assets/logo.png" alt="VoxBridge" width="220">
</p>

# VoxBridge

VoxBridge acompanha uma conversa, mostra a transcrição e a tradução e gera
sugestões de resposta em português e inglês. Pensado para conversas técnicas:
um glossário editável faz a tradução respeitar termos como *firmware*,
*datasheet* e *sistema embarcado*.

## Como funciona

1. Você inicia a conversa na interface e permite o acesso ao microfone.
2. A fala é reconhecida e transcrita na tela.
3. A transcrição é traduzida, respeitando o glossário técnico.
4. Uma sugestão de resposta é gerada localmente, em português e inglês,
   para você entender e responder.

## Privacidade: offline é o padrão

- **Modo offline (padrão):** áudio, reconhecimento de voz (Vosk), tradução
  (Argos Translate) e sugestões de IA (Ollama) rodam no seu computador.
  Nada é enviado para serviços externos.
- **Modo online (opcional, só se você selecionar):** o navegador pode enviar
  áudio ao serviço de reconhecimento de voz e os trechos reconhecidos são
  enviados ao MyMemory, que pode reter os segmentos. Use somente com
  autorização dos participantes e confira as regras da reunião.
- O áudio não é gravado pelo aplicativo.

## Glossário técnico editável

Edite `glossary.json` para adicionar, remover ou ajustar termos por par de
idiomas (`en-pt`, `pt-en`). Exemplo:

```json
{
  "en-pt": {
    "firmware": "firmware",
    "embedded system": "sistema embarcado"
  }
}
```

Os termos do glossário são protegidos antes da tradução e restaurados na
forma preferida depois dela. Reinicie o VoxBridge após editar o arquivo.

## Usar no Windows

1. Instale o Ollama em <https://ollama.com/download/windows>.
2. Baixe o modelo com `.\setup_ai.ps1` (aproximadamente 1,9 GB; requer
   espaço adicional para execução).
3. Para o modo offline completo, rode `setup_offline.ps1` uma vez, com
   internet, para baixar os modelos locais.
4. Execute `VoxBridge-windows-amd64.exe` e permita o acesso ao microfone
   no navegador.

No macOS e Linux, instale o Ollama em <https://ollama.com/download> e
execute `./setup_ai.sh` antes de abrir o arquivo VoxBridge da sua
plataforma. O primeiro download do modelo de IA usa cerca de 1,9 GB; o
sistema precisa de espaço adicional para executá-lo.

## Aviso de segurança do executável não assinado

Os executáveis ainda não são assinados digitalmente, então o sistema pode
mostrar um aviso ao abrir um arquivo baixado. Isso é esperado para este
projeto; só prossiga se você baixou o arquivo da página oficial de
releases deste repositório.

- **Windows (SmartScreen):** clique em "Mais informações" e depois em
  "Executar assim mesmo".
- **macOS (Gatekeeper):** clique com o botão direito no arquivo, escolha
  "Abrir" e confirme; ou libere em Ajustes do Sistema → Privacidade e
  Segurança.

## Criar o executável desta plataforma

Com Python 3.12 ou mais recente:

```powershell
python -m pip install -r requirements-build.txt
python build.py
```

O executável único aparece em `dist/`. Ao abrir, ele inicia o servidor
local e abre o navegador. O build inclui a interface, o glossário, as
dependências Python e os modelos Vosk. Cada release é gerada para um
sistema e arquitetura específicos. Ollama e o modelo de IA são
configurados separadamente para não incluir o modelo de 1,9 GB no
executável.

## Builds para outros sistemas

O workflow do GitHub Actions gera um executável para Windows x64, macOS
Apple Silicon e Linux x86_64. Execute o workflow manualmente para obter
artefatos ou publique uma tag `v*` para gerar uma release.

## Testes

```bash
python -m unittest discover -s tests
```
