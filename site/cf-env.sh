# source me: exports Cloudflare credentials for wrangler from ~/api-keys/cloudflare-algoluna (never committed)
F=~/api-keys/cloudflare-algoluna
export CLOUDFLARE_API_TOKEN=$(awk '/Your API Token/{getline; while($0==""){getline}; print; exit}' $F)
export CLOUDFLARE_ACCOUNT_ID=$(awk '/Account ID/{getline; while($0==""){getline}; print; exit}' $F)
