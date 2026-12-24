from talon import Module, actions

mod = Module()

@mod.action_class
class HorizontalScroll:
    def john_horizontal_scroll(amount: int):
        """Scroll the region under the pointer horizontally."""
        actions.mouse_scroll(x=amount, y=0)
