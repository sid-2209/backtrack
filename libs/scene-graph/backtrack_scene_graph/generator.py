"""
Scene Graph Generator

Generates scene graphs from images using object detection and
spatial relationship extraction (ISGR pipeline).
"""

from typing import Optional
import uuid
import logging

from PIL import Image

from backtrack_scene_graph.graph import (
    SceneGraph,
    SceneNode,
    SceneEdge,
    BoundingBox,
    RelationType,
)
from backtrack_scene_graph.spatial import SpatialRelationExtractor, SpatialConfig

logger = logging.getLogger(__name__)


class SceneGraphGenerator:
    """
    Generates VLM-native scene graphs from images.
    
    Pipeline:
    1. Object detection (YOLO-World for open-vocabulary)
    2. Spatial relationship extraction
    3. Functional/interaction relationship inference (ISGR)
    4. OCR for text regions
    
    Example:
        generator = SceneGraphGenerator()
        scene_graph = generator.generate(image)
        
        # Access graph structure
        for node in scene_graph.nodes:
            print(f"{node.label}: {node.bbox}")
        
        for edge in scene_graph.edges:
            print(f"{edge.source_id} --{edge.relation}--> {edge.target_id}")
    """
    
    def __init__(
        self,
        object_detector_model: str = "yolov8x-worldv2.pt",
        min_confidence: float = 0.3,
        extract_text: bool = True,
        spatial_config: Optional[SpatialConfig] = None,
        device: str = "cuda",
    ):
        self.object_detector_model = object_detector_model
        self.min_confidence = min_confidence
        self.extract_text = extract_text
        self.device = device
        
        self.spatial_extractor = SpatialRelationExtractor(
            spatial_config or SpatialConfig()
        )
        
        self._detector = None
        self._ocr = None
    
    def _get_detector(self):
        """Lazy load object detector."""
        if self._detector is None:
            try:
                from ultralytics import YOLO
                self._detector = YOLO(self.object_detector_model)
                logger.info(f"Loaded object detector: {self.object_detector_model}")
            except Exception as e:
                logger.error(f"Failed to load object detector: {e}")
                raise
        return self._detector
    
    def _get_ocr(self):
        """Lazy load OCR engine."""
        if self._ocr is None and self.extract_text:
            try:
                import easyocr
                self._ocr = easyocr.Reader(['en'])
                logger.info("Loaded EasyOCR")
            except ImportError:
                logger.warning("EasyOCR not installed, text extraction disabled")
                self.extract_text = False
        return self._ocr
    
    def generate(
        self,
        image: Image.Image,
        memory_id: Optional[str] = None,
        include_text: Optional[bool] = None,
    ) -> SceneGraph:
        """
        Generate a scene graph from an image.
        
        Args:
            image: PIL Image to process
            memory_id: Optional ID to link to memory
            include_text: Override default text extraction setting
        
        Returns:
            Complete SceneGraph with nodes and edges
        """
        graph_id = str(uuid.uuid4())
        
        # Get image dimensions
        width, height = image.size
        
        # Detect objects
        nodes = self._detect_objects(image)
        
        # Extract text regions
        if include_text if include_text is not None else self.extract_text:
            text_nodes = self._extract_text_regions(image)
            nodes.extend(text_nodes)
        
        # Extract spatial relationships
        spatial_edges = self.spatial_extractor.extract(nodes)
        
        # Infer functional/interaction relationships (ISGR extension)
        interaction_edges = self._infer_interactions(nodes, spatial_edges)
        
        # Combine all edges
        all_edges = spatial_edges + interaction_edges
        
        return SceneGraph(
            id=graph_id,
            memory_id=memory_id,
            nodes=nodes,
            edges=all_edges,
            image_width=width,
            image_height=height,
        )
    
    def _detect_objects(self, image: Image.Image) -> list[SceneNode]:
        """Detect objects in image and create nodes."""
        detector = self._get_detector()
        
        results = detector(image, verbose=False)
        nodes = []
        
        for result in results:
            boxes = result.boxes
            for i in range(len(boxes)):
                conf = float(boxes.conf[i])
                if conf < self.min_confidence:
                    continue
                
                box = boxes.xyxy[i].cpu().numpy()
                label = result.names[int(boxes.cls[i])]
                
                node_id = str(uuid.uuid4())[:8]
                nodes.append(SceneNode(
                    id=f"obj_{node_id}",
                    label=label,
                    bbox=BoundingBox(
                        x=float(box[0]),
                        y=float(box[1]),
                        width=float(box[2] - box[0]),
                        height=float(box[3] - box[1]),
                    ),
                    confidence=conf,
                    node_type="object",
                ))
        
        return nodes
    
    def _extract_text_regions(self, image: Image.Image) -> list[SceneNode]:
        """Extract text regions using OCR."""
        ocr = self._get_ocr()
        if ocr is None:
            return []
        
        import numpy as np
        image_np = np.array(image)
        
        results = ocr.readtext(image_np)
        nodes = []
        
        for result in results:
            bbox_points, text, confidence = result
            
            if confidence < self.min_confidence:
                continue
            
            # Convert polygon to bounding box
            x_coords = [p[0] for p in bbox_points]
            y_coords = [p[1] for p in bbox_points]
            
            node_id = str(uuid.uuid4())[:8]
            nodes.append(SceneNode(
                id=f"text_{node_id}",
                label="text_region",
                bbox=BoundingBox(
                    x=min(x_coords),
                    y=min(y_coords),
                    width=max(x_coords) - min(x_coords),
                    height=max(y_coords) - min(y_coords),
                ),
                confidence=confidence,
                text_content=text,
                node_type="text_region",
            ))
        
        return nodes
    
    def _infer_interactions(
        self,
        nodes: list[SceneNode],
        spatial_edges: list[SceneEdge],
    ) -> list[SceneEdge]:
        """
        Infer functional/interaction relationships (ISGR).
        
        Uses object labels and spatial context to infer higher-level
        relationships like 'uses', 'displays', 'controls'.
        """
        interaction_edges = []
        
        # Build label-to-nodes mapping
        label_nodes = {}
        for node in nodes:
            label = node.label.lower()
            if label not in label_nodes:
                label_nodes[label] = []
            label_nodes[label].append(node)
        
        # Infer text display relationships
        for node in nodes:
            if node.node_type == "text_region":
                # Find the object that likely displays this text
                for edge in spatial_edges:
                    if edge.target_id == node.id and edge.relation == RelationType.CONTAINS:
                        interaction_edges.append(SceneEdge(
                            source_id=edge.source_id,
                            target_id=node.id,
                            relation=RelationType.DISPLAYS,
                            confidence=edge.confidence * 0.9,
                        ))
        
        # Infer common interaction patterns
        interaction_patterns = [
            # (subject_labels, object_labels, relation)
            (["person", "hand"], ["phone", "laptop", "keyboard", "mouse"], RelationType.USES),
            (["button", "switch"], ["light", "lamp", "screen"], RelationType.CONTROLS),
            (["chart", "graph", "table"], ["data", "value", "label"], RelationType.DISPLAYS),
        ]
        
        for subject_labels, object_labels, relation in interaction_patterns:
            for subj_label in subject_labels:
                for obj_label in object_labels:
                    if subj_label in label_nodes and obj_label in label_nodes:
                        for subj_node in label_nodes[subj_label]:
                            for obj_node in label_nodes[obj_label]:
                                # Check if spatially related
                                for edge in spatial_edges:
                                    if (edge.source_id == subj_node.id and 
                                        edge.target_id == obj_node.id):
                                        interaction_edges.append(SceneEdge(
                                            source_id=subj_node.id,
                                            target_id=obj_node.id,
                                            relation=relation,
                                            confidence=edge.confidence * 0.7,
                                        ))
                                        break
        
        return interaction_edges
    
    def generate_batch(
        self,
        images: list[Image.Image],
    ) -> list[SceneGraph]:
        """Generate scene graphs for multiple images."""
        return [self.generate(img) for img in images]
