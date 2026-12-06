"""Shared pvbatch helpers of the example renderers: views, labels and the frame loop."""

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import Any

from paraview import simple

WHITE = [1.0, 1.0, 1.0]
INK = [0.1, 0.1, 0.1]
WATER = [0.10, 0.35, 0.80]


def _arguments() -> argparse.Namespace:
    """The command line every example renderer takes."""
    parser = argparse.ArgumentParser()
    parser.add_argument("case", type=Path, help="the case's .foam file")
    parser.add_argument("frames", type=Path, help="directory for p000.png, p001.png, ...")
    parser.add_argument("--raytrace", action="store_true", help="OSPRay path tracer")
    parser.add_argument("--state", type=Path, help="save a ParaView state here, no frames")
    return parser.parse_args()


def white_view(size: list[int], raytrace: bool) -> Any:
    """A render view with a white background, raster or path traced."""
    view = simple.CreateView("RenderView")
    view.ViewSize = size
    view.OrientationAxesVisibility = 0
    view.UseColorPaletteForBackground = 0
    view.BackgroundColorMode = "Single Color"
    view.Background = WHITE
    if raytrace:
        view.EnableRayTracing = 1
        view.BackEnd = "OSPRay pathtracer"
        view.SamplesPerPixel = 16
        view.Shadows = 1
        view.UseToneMapping = 1
        view.Denoise = 1
        # the path tracer shows the environment colour, not Background
        view.UseGradientEnvironmentalBG = 0
        view.EnvironmentalBG = WHITE
        light = simple.AddLight(view=view)
        light.Coords = "Ambient"
        light.Intensity = 0.4
    return view


def plain(source: Any, view: Any, color: list[float], opacity: float = 1.0) -> Any:
    """Show a source in one colour."""
    display = simple.Show(source, view)
    display.ColorArrayName = [None, ""]
    display.DiffuseColor = color
    display.AmbientColor = color
    display.Opacity = opacity
    return display


def time_label(view: Any) -> Any:
    """A dark text source in the view's upper left corner."""
    label = simple.Text(registrationName="time label")
    display = simple.Show(label, view)
    display.WindowLocation = "Upper Left Corner"
    display.FontSize = 18
    display.Color = INK
    return label


def render(build: Callable[[Any, bool], tuple[list[Any], Any, Callable[[float], str]]]) -> None:
    """Build an example's scene from its reader, then save a state or one png per write time.

    ``build(reader, raytrace)`` returns the views, the layout and the label text for a time.
    """
    args = _arguments()
    # the initial state is a frame too; SkipZeroTime only counts if set before FileName
    reader = simple.OpenFOAMReader(registrationName=args.case.name, SkipZeroTime=0)
    reader.FileName = str(args.case)
    reader.UpdatePipelineInformation()
    reader.Createcelltopointfiltereddata = 1
    views, layout, text = build(reader, args.raytrace)
    label = time_label(views[0])
    times = list(reader.TimestepValues)
    if args.state is not None:
        simple.GetAnimationScene().UpdateAnimationUsingDataTimeSteps()
        simple.SaveState(str(args.state))
        return
    args.frames.mkdir(parents=True, exist_ok=True)
    size = [int(layout.GetSize()[0]), int(layout.GetSize()[1])]
    for index, time in enumerate(times):
        for view in views:
            view.ViewTime = time
        label.Text = text(time)
        simple.SaveScreenshot(str(args.frames / f"p{index:03d}.png"), layout, ImageResolution=size)
        print(f"frame {index} t = {time:g}", flush=True)
