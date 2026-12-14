# VoxBridge

VoxBridge acompanha uma conversa, mostra a transcricao e a traducao e gera sugestoes de resposta em portugues e ingles.

## Usar no Windows

1. Instale o Ollama em <https://ollama.com/download/windows>.
2. Baixe o modelo com `.\setup_ai.ps1` (aproximadamente 1,9 GB; requer espaco adicional para execucao).
3. Execute `VoxBridge-windows-amd64.exe` e permita o acesso ao microfone no navegador.

No macOS e Linux, instale o Ollama em <https://ollama.com/download> e execute `./setup_ai.sh` antes de abrir o arquivo VoxBridge da sua plataforma. O primeiro download do modelo de IA usa cerca de 1,9 GB; o sistema precisa de espaco adicional para executa-lo.

As sugestoes sao geradas localmente pelo Ollama. O modo online de reconhecimento de voz e a traducao MyMemory podem enviar audio ou texto a servicos externos; escolha o modo offline se quiser processar a fala localmente.

## Criar o executavel desta plataforma

Com Python 3.12 ou mais recente:

```powershell
python -m pip install -r requirements-build.txt
python build.py
```

O executavel unico aparece em `dist/`. Ao abrir, ele inicia o servidor local e abre o navegador. O build inclui a interface, as dependencias Python e os modelos Vosk. Cada release e gerada para um sistema e arquitetura especificos. Ollama e o modelo de IA sao configurados separadamente para nao incluir o modelo de 1,9 GB no executavel.

## Builds para outros sistemas

O workflow do GitHub Actions gera um executavel para Windows x64, macOS Apple Silicon e Linux x86_64. Execute o workflow manualmente para obter artefatos ou publique uma tag `v*` para gerar uma release. Esses arquivos ainda nao sao assinados; o macOS pode mostrar um aviso de seguranca ao abrir um aplicativo baixado.
