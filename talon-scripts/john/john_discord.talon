# Discord scrolling by area. Add "more" for a bigger jump: "scroll chat up more"
app.name: Discord
-
scroll (chat | messages) up: user.john_scroll_area(900, 0, -600)
scroll (chat | messages) down: user.john_scroll_area(900, 0, 600)
scroll (chat | messages) up more: user.john_scroll_area(900, 0, -2000)
scroll (chat | messages) down more: user.john_scroll_area(900, 0, 2000)
scroll (channels | channel list) up: user.john_scroll_area(220, 0, -500)
scroll (channels | channel list) down: user.john_scroll_area(220, 0, 500)
scroll (servers | server list) up: user.john_scroll_area(36, 0, -500)
scroll (servers | server list) down: user.john_scroll_area(36, 0, 500)
scroll (members | member list | people) up: user.john_scroll_area(120, 1, -500)
scroll (members | member list | people) down: user.john_scroll_area(120, 1, 500)
^scroll up$: user.john_scroll_area(900, 0, -600)
^scroll down$: user.john_scroll_area(900, 0, 600)

^(click | click on | select) <user.text>$: user.john_reason("click on {text}")
^find <user.text>$: user.john_reason("point to {text}")
