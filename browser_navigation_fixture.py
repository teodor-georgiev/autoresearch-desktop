"""Navigate retained workspace tools via the secondary menu."""
def open_workspace_tool(page,name):
 menu=page.get_by_role("button",name="All tools",exact=True)
 if menu.get_attribute("aria-expanded")!="true":menu.click()
 page.get_by_role("navigation",name="All workspace tools").get_by_role("button",name=name,exact=True).click()
