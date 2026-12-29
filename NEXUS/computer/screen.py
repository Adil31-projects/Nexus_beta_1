"""Screen capture adapter interface."""
class ScreenCapture:
    def capture(self, region=None):
        raise NotImplementedError("Connect the existing vision/screen implementation here")
