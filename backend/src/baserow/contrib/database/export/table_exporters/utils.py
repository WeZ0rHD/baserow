from collections import OrderedDict


def build_headers(ordered_field_objects):
    """
    Builds an ordered mapping from the field database name to a unique human
    readable name that can be used as a key or tag in structured exports.

    :param ordered_field_objects: The ordered field objects of the exported table.
    :return: An OrderedDict mapping database names to unique display names.
    """

    headers = OrderedDict({"id": "id"})
    used_names = {"id"}

    for field_object in ordered_field_objects:
        display_name = field_object["field"].name
        unique_name = display_name
        index = 2
        while unique_name in used_names:
            unique_name = f"{display_name} ({index})"
            index += 1
        used_names.add(unique_name)
        headers[field_object["name"]] = unique_name

    return headers
