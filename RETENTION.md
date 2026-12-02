# Retenção e preservação

Referências: [docs/RETENCAO_E_AUDITORIA.md](docs/RETENCAO_E_AUDITORIA.md), [docs/ARCHIVE_PRESERVATION.md](docs/ARCHIVE_PRESERVATION.md), [docs/PUBLICATION_CANDIDATE.md](docs/PUBLICATION_CANDIDATE.md).

A política protege o último relatório, fechamentos e janelas recentes conforme retention.py; seleção não é autorização de remoção. Limites de revisão: 5.000 JSON e 500 HTML. O agendamento de revisão é somente leitura. Não confundir tamanho da árvore, histórico Git, artefato comprimido e candidato Pages.

Qualquer intervenção no legado exige custodiante, destino privado autorizado, cópia independente, verificação por revisão/hash e teste de restauração do histórico necessário. A ferramenta archive_manifest.py verifica arquivos rastreados de uma revisão, não realiza cópia nem certifica isolamento. Não publicar manifestos reais em Actions.

O candidato operacional preserva relatórios atuais, séries e catálogo adaptado; exclui caminhos históricos individuais do piloto apenas, não do repositório. Migração Pages, despublicação, exclusão e eventual tratamento de histórico exigem decisão específica. Auditoria de identificadores conhecidos não garante anonimização.
