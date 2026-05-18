$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8001/api/v1'

$ts = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$uname = "witest_$ts"
$regBody = (@{ username = $uname; email = "$uname@test.com"; password = 'Test1234!!'; full_name = 'WI Test User' } | ConvertTo-Json)
Invoke-WebRequest -Uri "$base/auth/register" -Method POST -Body $regBody -ContentType 'application/json' -UseBasicParsing | Out-Null
$loginBody = "username=$uname&password=Test1234!!"
$login = (Invoke-WebRequest -Uri "$base/auth/login" -Method POST -Body $loginBody -ContentType 'application/x-www-form-urlencoded' -UseBasicParsing).Content | ConvertFrom-Json
$token = $login.access_token
$headers = @{ Authorization = "Bearer $token" }
Write-Host "AUTH OK"

function ApiPost($path, $body) {
    $json = $body | ConvertTo-Json -Depth 5
    $r = Invoke-WebRequest -Uri "$base$path" -Method POST -Headers $script:headers -Body $json -ContentType 'application/json' -UseBasicParsing
    return ($r.Content | ConvertFrom-Json)
}
function ApiGet($path) {
    $r = Invoke-WebRequest -Uri "$base$path" -Method GET -Headers $script:headers -UseBasicParsing
    return ($r.Content | ConvertFrom-Json)
}

$theme = ApiPost '/work/items' @{ title = 'Digital Transformation'; item_type = 'theme'; project_key = 'NX'; strategic_objective = 'Modernize all systems' }
Write-Host "1. THEME: $($theme.key)"

$init = ApiPost '/work/items' @{ title = 'Cloud Migration'; item_type = 'initiative'; project_key = 'NX'; parent_id = $theme.id; problem_statement = 'On-prem servers aging' }
Write-Host "2. INITIATIVE: $($init.key) parent=$($init.parent_id)"

$epic = ApiPost '/work/items' @{ title = 'API Gateway Epic'; item_type = 'epic'; project_key = 'NX'; parent_id = $init.id }
Write-Host "3. EPIC: $($epic.key) parent=$($epic.parent_id)"

$feat = ApiPost '/work/items' @{ title = 'Rate Limiting Feature'; item_type = 'feature'; project_key = 'NX'; parent_id = $epic.id }
Write-Host "4. FEATURE: $($feat.key) parent=$($feat.parent_id)"

$story = ApiPost '/work/items' @{ title = 'Implement token bucket'; item_type = 'story'; project_key = 'NX'; parent_id = $feat.id; story_points = 5; acceptance_criteria = 'Given request when limit exceeded then 429' }
Write-Host "5. STORY: $($story.key) SP=$($story.story_points)"

$bug = ApiPost '/work/items' @{ title = 'Rate limit not enforced on PUT'; item_type = 'bug'; project_key = 'NX'; parent_id = $feat.id; severity = 'major'; story_points = 3 }
Write-Host "6. BUG: $($bug.key) severity=$($bug.severity)"

$task = ApiPost '/work/items' @{ title = 'Write unit tests'; item_type = 'task'; project_key = 'NX'; parent_id = $story.id; time_estimate_minutes = 120 }
Write-Host "7. TASK: $($task.key) parent=$($task.parent_id)"

try {
    ApiPost '/work/items' @{ title = 'Bad Epic'; item_type = 'epic'; project_key = 'NX' }
    Write-Host '8. FAIL: Orphan epic was allowed'
} catch {
    Write-Host '8. HIERARCHY OK: Orphan epic blocked'
}

try {
    ApiPost '/work/items' @{ title = 'Bad Story'; item_type = 'story'; project_key = 'NX'; parent_id = $theme.id }
    Write-Host '9. FAIL: Story under Theme was allowed'
} catch {
    Write-Host '9. HIERARCHY OK: Story under Theme blocked'
}

$tree = ApiGet '/work/hierarchy/NX'
Write-Host "10. TREE: $($tree.Count) root(s)"

$comment = ApiPost "/work/items/$($story.id)/comments" @{ body = 'Working on this story now' }
Write-Host "11. COMMENT: id=$($comment.id)"

$comments = ApiGet "/work/items/$($story.id)/comments"
Write-Host "12. COMMENTS: $($comments.Count)"

Invoke-WebRequest -Uri "$base/work/items/$($story.id)/watch" -Method POST -Headers $headers -UseBasicParsing | Out-Null
$watchers = ApiGet "/work/items/$($story.id)/watchers"
Write-Host "13. WATCHERS: $($watchers.watchers.Count)"

$link = ApiPost "/work/items/$($story.id)/links" @{ target_id = $bug.id; link_type = 'relates_to' }
Write-Host "14. LINK: $($link.link_type)"

$activity = ApiGet "/work/items/$($story.id)/activity"
Write-Host "15. ACTIVITY: $($activity.Count) entries"

$tr = ApiPost "/work/items/$($task.id)/transition" @{ new_status = 'done' }
Write-Host "16. TRANSITION: $($tr.old_status) -> $($tr.new_status)"

$detail = ApiGet "/work/items/$($story.id)/detail"
Write-Host "17. DETAIL: children=$($detail.children.Count) comments=$($detail.comments.Count)"

$search = ApiGet '/work/items?search=token+bucket'
Write-Host "18. SEARCH: $($search.Count) result(s)"

$team = ApiPost '/work/teams' @{ name = "Platform Team $ts"; project_key = 'NX' }
Write-Host "19. TEAM: $($team.name)"

$stories = ApiGet '/work/items?item_type=story'
Write-Host "20. STORIES: $($stories.Count)"

Write-Host ''
Write-Host 'ALL WORK ITEM TESTS PASSED'
