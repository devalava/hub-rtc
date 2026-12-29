# ADR004 - Login por usuário e senha, com token assinado

## Data

> 01/12/2026

## Status

> Aceito

## Contexto

- O Hub é publicado na internet (Tailscale Funnel) e qualquer pessoa com o endereço podia
  usá-lo. A Fase 6 começa por controlar o acesso.
- O uso é de pessoas identificadas, cada uma com usuário e senha (hoje uma só, mas devem ser
  várias). O Hub roda no Docker do PC do desenvolvedor, depois num servidor da empresa;
  não podemos depender de um proxy ou de um provedor de identidade que ainda não existe.
- A tela também é servida pelo GitHub Pages, em outro domínio que o do Hub: cookies de sessão
  entre os dois são frágeis (terceiros bloqueados, `SameSite`), e o CORS já está configurado.

## Decisão

- O login fica no próprio Hub, só com a biblioteca padrão do Python (sem dependência nova).
- Usuários num arquivo JSON no volume `hub-dados`, com senha em **scrypt** (sal por usuário).
  O arquivo é relido a cada pedido, então o comando de cadastro vale sem reiniciar o Hub.
  Quem cadastra usa `python -m hub_rtc.gerir_usuarios`; não há tela de cadastro.
- A sessão é um **token assinado (HMAC-SHA256) com validade (30 dias)**, enviado em
  `Authorization: Bearer`. O Hub não guarda sessões. O segredo da assinatura é gerado na
  primeira execução e fica no mesmo volume. Remover o usuário invalida as sessões dele, porque
  o Hub confere se ele ainda existe a cada pedido.
- O token fica no `localStorage` do navegador (não é cookie), o que serve igual ao Hub e ao Pages.
- Cinco senhas erradas seguidas bloqueiam o usuário por 5 minutos (contagem na memória).
  Usuário inexistente e senha errada têm a mesma resposta e o mesmo tempo.
- Ficam abertos: as telas, `/api/saude` (versão) e `/api/entrar`.
- **Papéis:** administrador e usuário comum. O papel fica no arquivo de usuários e é lido a cada
  pedido (não vai no token), então promover ou rebaixar vale na hora. A tela e a API de
  administração (`/api/admin/usuarios`) exigem administrador. Ninguém remove o próprio usuário e
  o último administrador não pode ser removido nem rebaixado.
- **Administração só pelo próprio Hub:** a tela `admin.html` não vai para o GitHub Pages
  (o workflow a apaga antes de publicar) e a API recusa (403) pedidos cujo `Origin` não seja o
  endereço do Hub. Quem não é navegador (curl, o comando) não envia `Origin` e passa só com o token.

## Consequências

- Depois do deploy, ninguém entra até alguém cadastrar um usuário: o Hub falha fechado.
- O token roubado vale até vencer (30 dias) ou até o usuário ser removido; não há "sair em todos
  os aparelhos". Trocar a senha **não** invalida sessões abertas.
- O bloqueio é por usuário e na memória: serve contra adivinhação, mas permite a quem souber um
  nome de usuário bloqueá-lo por alguns minutos, e reiniciar o Hub zera a contagem.
- Perder o volume `hub-dados` apaga os usuários. Fazer cópia do volume faz parte da Fase 6.
- Se a empresa passar a ter um provedor de identidade (SSO), o Hub troca `UsuariosEmArquivo`
  e `SessoesHmac` por adaptadores novos, sem mexer em casos de uso nem em rotas.

## Nota de 2026-12-23

A contagem de senhas erradas deixou de ficar na memória: agora é gravada em
`tentativas.sqlite3`, no volume de dados, e reiniciar o Hub não a zera mais. Os limites (5 erros,
5 minutos) e o bloqueio por nome de usuário continuam os mesmos.

## Nota de 2026-12-29

O bloqueio passou a contar por nome e endereço de origem (5), por endereço (20) e por nome no total
(30). O endereço só é considerado quando um proxy o informa. "Sair" passou a encerrar a sessão no servidor: o Hub guarda o resumo dos tokens encerrados até
a data em que venceriam.

