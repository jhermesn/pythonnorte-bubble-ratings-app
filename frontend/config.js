// Template de configuração: os placeholders abaixo são substituídos pelo
// workflow de CD (lendo os valores publicados em SSM Parameter Store pelo
// repo `pythonnorte-bubble-ratings-infra`) antes do sync para o S3.
window.APP_CONFIG = {
  HTTP_API_URL: "__HTTP_API_URL__",
  WS_API_URL: "__WS_API_URL__",
};
