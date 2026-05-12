#!/usr/bin/env bash
BASE="http://localhost:8000/api"
S="────────────────────────────────────────"

echo "╔══════════════════════════════════════════╗"
echo "║       COLLABDOCS API - FULL TEST         ║"
echo "╚══════════════════════════════════════════╝"

# 1. Register Alice (login if already exists)
echo -e "\n$S\n[1] POST /users/register/ — Register Alice\n$S"
ALICE=$(curl -s -X POST $BASE/users/register/ \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","email":"alice@test.com","password":"pass1234!","password_confirm":"pass1234!","bio":"Alice the admin"}')
if echo "$ALICE" | jq -e '.tokens' > /dev/null 2>&1; then
  echo "$ALICE" | jq .
  TOKEN=$(echo "$ALICE" | jq -r '.tokens.access')
  REFRESH=$(echo "$ALICE" | jq -r '.tokens.refresh')
  ALICE_ID=$(echo "$ALICE" | jq -r '.user.id')
else
  echo "(Alice exists — logging in instead)"
  LOGIN=$(curl -s -X POST $BASE/token/ -H "Content-Type: application/json" \
    -d '{"username":"alice","password":"pass1234!"}')
  echo "$LOGIN" | jq .
  TOKEN=$(echo "$LOGIN" | jq -r '.access')
  REFRESH=$(echo "$LOGIN" | jq -r '.refresh')
  ALICE_ID=$(curl -s $BASE/users/me/ -H "Authorization: Bearer $TOKEN" | jq -r '.id')
fi

# 2. Register Bob (login if already exists)
echo -e "\n$S\n[2] POST /users/register/ — Register Bob\n$S"
BOB=$(curl -s -X POST $BASE/users/register/ \
  -H "Content-Type: application/json" \
  -d '{"username":"bob","email":"bob@test.com","password":"pass1234!","password_confirm":"pass1234!","bio":"Bob the editor"}')
if echo "$BOB" | jq -e '.tokens' > /dev/null 2>&1; then
  echo "$BOB" | jq .
  BOB_ID=$(echo "$BOB" | jq -r '.user.id')
else
  echo "(Bob exists — fetching id via login)"
  BOB_TOKEN=$(curl -s -X POST $BASE/token/ -H "Content-Type: application/json" \
    -d '{"username":"bob","password":"pass1234!"}' | jq -r '.access')
  BOB_ID=$(curl -s $BASE/users/me/ -H "Authorization: Bearer $BOB_TOKEN" | jq -r '.id')
  echo "Bob ID: $BOB_ID"
fi

# 3. Login
echo -e "\n$S\n[3] POST /token/ — Login\n$S"
curl -s -X POST $BASE/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"pass1234!"}' | jq .

# 4. Get My Profile
echo -e "\n$S\n[4] GET /users/me/ — My Profile\n$S"
curl -s $BASE/users/me/ -H "Authorization: Bearer $TOKEN" | jq .

# 5. Update My Profile
echo -e "\n$S\n[5] PATCH /users/me/ — Update Profile\n$S"
curl -s -X PATCH $BASE/users/me/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"bio":"Updated Alice bio"}' | jq .

# 6. Create Workspace
echo -e "\n$S\n[6] POST /workspaces/ — Create Workspace\n$S"
WS=$(curl -s -X POST $BASE/workspaces/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Engineering Hub","description":"Main eng workspace"}')
echo "$WS" | jq .
WS_ID=$(echo "$WS" | jq -r '.id')

# 7. List Workspaces
echo -e "\n$S\n[7] GET /workspaces/ — List Workspaces\n$S"
curl -s $BASE/workspaces/ -H "Authorization: Bearer $TOKEN" | jq .

# 8. Workspace Stats
echo -e "\n$S\n[8] GET /workspaces/{id}/stats/ — Stats\n$S"
curl -s $BASE/workspaces/$WS_ID/stats/ -H "Authorization: Bearer $TOKEN" | jq .

# 9. List Members
echo -e "\n$S\n[9] GET /workspaces/{id}/members/ — List Members\n$S"
curl -s $BASE/workspaces/$WS_ID/members/ -H "Authorization: Bearer $TOKEN" | jq .

# 10. Add Member
echo -e "\n$S\n[10] POST /workspaces/{id}/members/add/ — Add Bob as editor\n$S"
curl -s -X POST $BASE/workspaces/$WS_ID/members/add/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"$BOB_ID\",\"role\":\"editor\"}" | jq .

# 11. Duplicate Member → 409
echo -e "\n$S\n[11] POST /workspaces/{id}/members/add/ — Duplicate → 409 Conflict\n$S"
curl -s -X POST $BASE/workspaces/$WS_ID/members/add/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"$BOB_ID\",\"role\":\"viewer\"}" | jq .

# 12. Create Tag python (fetch existing if already created)
echo -e "\n$S\n[12] POST /tags/ — Create Tag 'python'\n$S"
TAG=$(curl -s -X POST $BASE/tags/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"python"}')
if echo "$TAG" | jq -e '.id' > /dev/null 2>&1; then
  echo "$TAG" | jq .
  TAG_ID=$(echo "$TAG" | jq -r '.id')
else
  echo "(python tag exists — fetching)"
  TAG_ID=$(curl -s $BASE/tags/ -H "Authorization: Bearer $TOKEN" | jq -r '.results[] | select(.name=="python") | .id')
  echo "TAG_ID: $TAG_ID"
fi

# 13. Create Tag django (fetch existing if already created)
echo -e "\n$S\n[13] POST /tags/ — Create Tag 'django'\n$S"
TAG2=$(curl -s -X POST $BASE/tags/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"django"}')
if echo "$TAG2" | jq -e '.id' > /dev/null 2>&1; then
  echo "$TAG2" | jq .
  TAG2_ID=$(echo "$TAG2" | jq -r '.id')
else
  echo "(django tag exists — fetching)"
  TAG2_ID=$(curl -s $BASE/tags/ -H "Authorization: Bearer $TOKEN" | jq -r '.results[] | select(.name=="django") | .id')
  echo "TAG2_ID: $TAG2_ID"
fi

# 14. Create Document
echo -e "\n$S\n[14] POST /documents/ — Create Document\n$S"
DOC=$(curl -s -X POST $BASE/documents/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"title\":\"Getting Started with Django\",\"content\":\"Django is a high-level Python web framework.\",\"workspace\":\"$WS_ID\",\"status\":\"draft\"}")
echo "$DOC" | jq .
DOC_ID=$(echo "$DOC" | jq -r '.id')

# 15. List Documents
echo -e "\n$S\n[15] GET /documents/?workspace=... — List Documents\n$S"
curl -s "$BASE/documents/?workspace=$WS_ID" -H "Authorization: Bearer $TOKEN" | jq .

# 16. Get Document
echo -e "\n$S\n[16] GET /documents/{id}/ — Get Document\n$S"
curl -s $BASE/documents/$DOC_ID/ -H "Authorization: Bearer $TOKEN" | jq .

# 17. Update Document
echo -e "\n$S\n[17] PATCH /documents/{id}/ — Update Document (creates version 2)\n$S"
curl -s -X PATCH $BASE/documents/$DOC_ID/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"content":"Updated: Django encourages rapid development and clean design.","status":"published"}' | jq .

# 18. Document Versions
echo -e "\n$S\n[18] GET /documents/{id}/versions/ — Versions\n$S"
curl -s $BASE/documents/$DOC_ID/versions/ -H "Authorization: Bearer $TOKEN" | jq .

# 19. Document Summary
echo -e "\n$S\n[19] GET /documents/{id}/summary/ — Summary\n$S"
curl -s $BASE/documents/$DOC_ID/summary/ -H "Authorization: Bearer $TOKEN" | jq .

# 20. Add Tags
echo -e "\n$S\n[20] POST /documents/{id}/tags/ — Add Tags\n$S"
curl -s -X POST $BASE/documents/$DOC_ID/tags/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"tag_ids\":[\"$TAG_ID\",\"$TAG2_ID\"]}" | jq .

# 21. Search Documents
echo -e "\n$S\n[21] GET /documents/?search=django — Search\n$S"
curl -s "$BASE/documents/?search=django" -H "Authorization: Bearer $TOKEN" | jq .

# 22. Filter by Status
echo -e "\n$S\n[22] GET /documents/?status=published — Filter by Status\n$S"
curl -s "$BASE/documents/?status=published" -H "Authorization: Bearer $TOKEN" | jq .

# 23. Tag → Documents
echo -e "\n$S\n[23] GET /tags/{id}/documents/ — Docs by Tag\n$S"
curl -s $BASE/tags/$TAG_ID/documents/ -H "Authorization: Bearer $TOKEN" | jq .

# 24. List Tags
echo -e "\n$S\n[24] GET /tags/ — List Tags\n$S"
curl -s $BASE/tags/ -H "Authorization: Bearer $TOKEN" | jq .

# 25. Create Top-level Comment
echo -e "\n$S\n[25] POST /comments/ — Top-level Comment\n$S"
COMMENT=$(curl -s -X POST $BASE/comments/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"document\":\"$DOC_ID\",\"content\":\"Great document! Very helpful.\"}")
echo "$COMMENT" | jq .
COMMENT_ID=$(echo "$COMMENT" | jq -r '.id')

# 26. Create Reply
echo -e "\n$S\n[26] POST /comments/ — Reply Comment\n$S"
curl -s -X POST $BASE/comments/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"document\":\"$DOC_ID\",\"content\":\"Thanks! Glad it helped.\",\"parent\":\"$COMMENT_ID\"}" | jq .

# 27. List Comments (with replies nested)
echo -e "\n$S\n[27] GET /comments/?document=... — List with Replies\n$S"
curl -s "$BASE/comments/?document=$DOC_ID" -H "Authorization: Bearer $TOKEN" | jq .

# 28. Update Comment
echo -e "\n$S\n[28] PATCH /comments/{id}/ — Update Comment\n$S"
curl -s -X PATCH $BASE/comments/$COMMENT_ID/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"content":"Great document! Very helpful indeed."}' | jq .

# 29. Remove Tag
echo -e "\n$S\n[29] DELETE /documents/{id}/tags/ — Remove Tag\n$S"
curl -s -X DELETE $BASE/documents/$DOC_ID/tags/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"tag_ids\":[\"$TAG2_ID\"]}" | jq .

# 30. Audit Logs
echo -e "\n$S\n[30] GET /audit-logs/ — All Audit Logs\n$S"
curl -s $BASE/audit-logs/ -H "Authorization: Bearer $TOKEN" | jq .

# 31. Filter Audit Logs
echo -e "\n$S\n[31] GET /audit-logs/?model_name=Document — Filter Logs\n$S"
curl -s "$BASE/audit-logs/?model_name=Document" -H "Authorization: Bearer $TOKEN" | jq .

# 32. Remove Member
echo -e "\n$S\n[32] DELETE /workspaces/{id}/members/remove/ — Remove Bob\n$S"
curl -s -o /dev/null -w "HTTP %{http_code}" -X DELETE $BASE/workspaces/$WS_ID/members/remove/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"$BOB_ID\"}"
echo ""

# 33. Delete Comment
echo -e "\n$S\n[33] DELETE /comments/{id}/ — Delete Comment\n$S"
curl -s -o /dev/null -w "HTTP %{http_code}" -X DELETE $BASE/comments/$COMMENT_ID/ \
  -H "Authorization: Bearer $TOKEN"
echo ""

# 34. Token Refresh
echo -e "\n$S\n[34] POST /token/refresh/ — Refresh Token\n$S"
curl -s -X POST http://localhost:8000/api/token/refresh/ \
  -H "Content-Type: application/json" \
  -d "{\"refresh\":\"$REFRESH\"}" | jq .

# 35. Workspace Stats (after documents added)
echo -e "\n$S\n[35] GET /workspaces/{id}/stats/ — Final Stats\n$S"
curl -s $BASE/workspaces/$WS_ID/stats/ -H "Authorization: Bearer $TOKEN" | jq .

echo -e "\n╔══════════════════════════════════════════╗"
echo "║        ALL 35 REQUESTS COMPLETE          ║"
echo "╚══════════════════════════════════════════╝"
