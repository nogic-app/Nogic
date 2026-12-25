"""Extract checks needed by the file-generation scorer."""

from pathlib import Path


def inspect_pptx(path: Path) -> tuple[int, str, bool, bool, bool]:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    from pptx.exc import PackageNotFoundError

    try:
        presentation = Presentation(str(path))
    except PackageNotFoundError as error:
        raise ValueError(f"Invalid presentation package: {path}") from error
    texts: list[str] = []
    has_chart = has_image = has_plant_card = False
    for slide in presentation.slides:
        slide_text: list[str] = []
        slide_has_image = False
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                slide_text.append(shape.text)
            if getattr(shape, "has_table", False):
                slide_text.extend(
                    cell.text for row in shape.table.rows for cell in row.cells
                )
            if getattr(shape, "has_chart", False):
                has_chart = True
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                has_image = slide_has_image = True
                image_labels = [str(getattr(shape.image, "filename", ""))]
                picture_properties = getattr(
                    getattr(shape._element, "nvPicPr", None), "cNvPr", None
                )
                if picture_properties is not None:
                    image_labels.extend(
                        (
                            picture_properties.get("descr", ""),
                            picture_properties.get("title", ""),
                        )
                    )
                has_chart |= any(
                    marker in label.casefold()
                    for label in image_labels
                    for marker in ("chart", "graph")
                )
        text = "\n".join(slide_text)
        texts.append(text)
        has_plant_card |= slide_has_image and "plant" in text.casefold()
    return (
        len(presentation.slides),
        "\n".join(texts),
        has_chart,
        has_image,
        has_plant_card,
    )
