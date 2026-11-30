# Vigia de preços: luz, gás, água e internet

Verifica as páginas listadas em `fontes.yaml` de hora a hora e envia uma notificação para o telemóvel quando aparecem ou desaparecem preços ou campanhas.

## Configuração (10 minutos, tudo grátis)

1. **No telemóvel:** instala a app **ntfy** (Android/iOS), toca em "+" e subscreve um tópico com um nome difícil de adivinhar, por exemplo `precos-casa-8f3k2q`. Quem souber o nome do tópico consegue ler as tuas notificações, por isso escolhe um nome aleatório.
2. **No GitHub:** cria uma conta (se ainda não tiveres) e um repositório novo **público** (ver "Frequência e custo"). Carrega lá todos os ficheiros desta pasta, incluindo a pasta `.github`.
3. No repositório, abre **Settings → Secrets and variables → Actions → New repository secret**. Dá-lhe o nome `NTFY_TOPIC` e, como valor, o nome do tópico que escolheste.
4. Abre o separador **Actions → Vigiar preços → Run workflow** para fazer a primeira execução. Essa execução só guarda os preços atuais e não envia avisos. A partir daí corre sozinho, de hora a hora.

## Ajustes

- **Fontes:** edita `fontes.yaml`. Funciona melhor se apontares para a página exata dos tarifários de cada fornecedor, em vez da página inicial.
- **Frequência e custo:** com cerca de 70 empresas, cada verificação demora 5 a 10 minutos. A conta grátis do GitHub tem minutos ilimitados em repositórios **públicos**, por isso recomendo criar o repositório como público. O nome do teu tópico ntfy continua secreto, porque fica guardado como segredo. Se preferires um repositório privado (2000 minutos por mês), muda a linha `cron` em `.github/workflows/vigiar.yml` para `"7 */6 * * *"`, ou seja, de 6 em 6 horas.
- **Registos oficiais:** a app também vigia as listas de comercializadores da ERSE e o registo de agregadores, que são as empresas autorizadas a comprar excedentes. Recebes um aviso quando entra ou sai uma empresa.
- **Avisos a mais (ruído):** acrescenta um `seletor` à fonte que está a gerar avisos sem interesse, para vigiar só o bloco dos preços.
- **Se uma página falhar 3 vezes seguidas,** recebes um aviso ⚠️ para corrigires o URL.
- O GitHub desliga os agendamentos ao fim de 60 dias sem atividade no repositório. Se isso acontecer, basta voltares a ativá-los no separador Actions.

## Testar no computador

```
pip install -r requirements.txt
python -m playwright install chromium
NTFY_TOPIC=o-teu-topico python monitor.py
```
